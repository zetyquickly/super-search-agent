"""Run the eval set through the agent, grade it with judge panels and trace checks, report.

    uv run python src/evaluation.py --exclude-source handwritten --label v1
    uv run python src/evaluation.py --buckets multihop --limit 3 --label smoke
    uv run python src/evaluation.py --regrade runs/<dir>      # re-grade saved traces, no agent calls

Writes runs/<timestamp>_<label>/: config.json, traces.jsonl, grades.jsonl, summary.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import anthropic
from rich.console import Console
from rich.progress import Progress
from rich.table import Table

from agent import DEFAULT_EFFORT, DEFAULT_MODEL, render_system_prompt, run_agent
from citations import gold_in, norm, verify
from judges import (
    GRADERS,
    GROUNDING_SYSTEM,
    JUDGE_MODELS,
    GroundingVerdict,
    call_judge,
    grounding_prompt,
)
from schemas import load_items

ROOT = Path(__file__).parent.parent
console = Console(highlight=False)

GRADER_FOR_BUCKET = {
    "no_search": "correctness",
    "control": "correctness",
    "freshness": "correctness",
    "multihop": "correctness",
    "deep_page": "correctness",
    "fresh_multihop": "correctness",
    "table_lookup": "correctness",
    "ambiguity": "ambiguity",
    "abstention": "abstention",
    "nonsense": "abstention",
}
PASS_LABELS = {"CORRECT", "PASS_CONTEXT", "PASS_EXPLICIT", "PROPER_ABSTENTION"}
BUCKET_ORDER = [
    "no_search",
    "control",
    "freshness",
    "multihop",
    "fresh_multihop",
    "table_lookup",
    "ambiguity",
    "deep_page",
    "abstention",
    "nonsense",
]
GROUNDING_SOURCE_CHARS = 80_000


# ----------------------------------------------------------------- trace checks (free)


def norm_title(t: str) -> str:
    return t.strip().replace("_", " ").casefold()


def retrieved_titles(trace: dict) -> tuple[list[str], list[str]]:
    """(titles seen in search results, titles whose full page was read)."""
    seen, read = [], []
    for c in trace["tool_calls"]:
        if c["is_error"]:
            continue
        if c["name"] == "search_wikipedia":
            seen += re.findall(r"^\[\d+\] (.+)$", c["output"], flags=re.M)
        elif c["name"] == "read_pages":
            read += [
                m.group(1)
                for m in re.finditer(r'^<page title="(.*?)"(.*?)>$', c["output"], re.M)
                if 'missing="true"' not in m.group(2)
            ]
    return seen, read


def cited_titles(answer: str) -> list[str]:
    # [Article Title] citations; skip numeric footnotes and markdown links.
    return [t for t in re.findall(r"\[([^\[\]]+)\](?!\()", answer) if not t.strip().isdigit()]


def trace_checks(item: dict, trace: dict) -> dict:
    calls = trace["tool_calls"]
    n_search = sum(c["name"] == "search_wikipedia" for c in calls)
    seen, read = retrieved_titles(trace)
    retrieved = {norm_title(t) for t in seen + read}
    cites = cited_titles(trace["answer"])
    valid = [c for c in cites if norm_title(c) in retrieved]
    exp = item.get("expect", {})
    behaviour = []  # (check, passed)
    if exp.get("search") is True:
        behaviour.append(("searched", n_search >= 1))
    if exp.get("search") is False:
        behaviour.append(("no_tool_calls", len(calls) == 0))
    if "max_tool_calls" in exp:
        behaviour.append(
            (f"tool_calls<={exp['max_tool_calls']}", len(calls) <= exp["max_tool_calls"])
        )
    gold = [norm_title(t) for t in item.get("gold_titles", [])]
    factual = GRADER_FOR_BUCKET[item["bucket"]] == "correctness"
    tool_text = norm(" ".join(c["output"] for c in calls if not c["is_error"]))
    return {
        # did the gold answer ever appear in what the tools returned? (retrieval vs reasoning)
        "evidence_retrieved": (
            gold_in(tool_text, item["gold_answers"]) if factual and calls else None
        ),
        "n_tool_calls": len(calls),
        "n_search": n_search,
        "n_read": len(calls) - n_search,
        "searched": bool(calls),
        "tool_errors": sum(c["is_error"] for c in calls),
        "behaviour": dict(behaviour),
        "behaviour_ok": all(ok for _, ok in behaviour) if behaviour else None,
        "cited": cites,
        "cited_valid": len(valid),
        "citation_validity": len(valid) / len(cites) if cites else None,
        "gold_title_recall": (
            (sum(t in retrieved for t in gold) / len(gold))
            if gold and (calls or exp.get("search"))
            else None
        ),
    }


def grounding_sources(trace: dict) -> str:
    parts = []
    for c in trace["tool_calls"]:
        if not c["is_error"]:
            parts.append(c["output"])
    text = "\n\n".join(parts)
    return text[:GROUNDING_SOURCE_CHARS]


# ----------------------------------------------------------------- run


def run_items(items, args, run_dir: Path, client) -> list[dict]:
    system = render_system_prompt(args.prompt)
    traces = {}
    with Progress(console=console) as prog, ThreadPoolExecutor(args.concurrency) as pool:
        task = prog.add_task("agent", total=len(items))
        futs = {
            pool.submit(
                run_agent,
                it["question"],
                model=args.model,
                effort=args.effort,
                system=system,
                client=client,
                use_tools=not args.no_tools,
            ): it
            for it in items
        }
        with (run_dir / "traces.jsonl").open("w", encoding="utf-8") as f:
            for fut in as_completed(futs):
                it = futs[fut]
                try:
                    r = fut.result()
                    tr = {k: v for k, v in asdict(r).items()}
                    tr["error"] = None
                except Exception as e:  # keep going; record the failure
                    tr = {
                        "question": it["question"],
                        "answer": "",
                        "tool_calls": [],
                        "error": f"{type(e).__name__}: {e}",
                        "cost_usd": 0.0,
                        "seconds": 0.0,
                    }
                tr["id"] = it["id"]
                traces[it["id"]] = tr
                f.write(json.dumps(tr, ensure_ascii=False) + "\n")
                prog.advance(task)
    return [traces[it["id"]] for it in items]


def grade(items, traces, args, client) -> list[dict]:
    judges = [JUDGE_MODELS[j] for j in args.judges.split(",")]
    gjudges = [JUDGE_MODELS[j] for j in args.ground_judges.split(",")] if args.ground_judges else []
    jobs = []  # (item_id, kind, model, system, user, verdict_model)
    for it, tr in zip(items, traces):
        if tr.get("error"):
            continue
        kind = GRADER_FOR_BUCKET[it["bucket"]]
        system, verdict_model, make = GRADERS[kind]
        for m in judges:
            jobs.append((it["id"], kind, m, system, make(it, tr["answer"]), verdict_model))
        if tr["tool_calls"] and gjudges:
            user = grounding_prompt(tr["answer"], grounding_sources(tr))
            for m in gjudges:
                jobs.append((it["id"], "grounding", m, GROUNDING_SYSTEM, user, GroundingVerdict))

    results: dict[str, dict] = {it["id"]: {"votes": {}, "grounding": {}} for it in items}
    citations = {}
    with ThreadPoolExecutor(args.concurrency) as pool:
        futs = {
            pool.submit(
                safe_verify,
                tr.get("answer", ""),
                it["gold_answers"] if GRADER_FOR_BUCKET[it["bucket"]] == "correctness" else None,
                it["question"],
            ): it["id"]
            for it, tr in zip(items, traces)
            if not tr.get("error")
        }
        for fut in as_completed(futs):
            citations[futs[fut]] = fut.result()
    with Progress(console=console) as prog, ThreadPoolExecutor(args.concurrency * 2) as pool:
        task = prog.add_task("judges", total=len(jobs))
        futs = {
            pool.submit(call_judge, client, m, s, u, sc): (iid, kind, m)
            for iid, kind, m, s, u, sc in jobs
        }
        for fut in as_completed(futs):
            iid, kind, m = futs[fut]
            res = fut.result()
            slot = "grounding" if kind == "grounding" else "votes"
            results[iid][slot][m] = res
            prog.advance(task)

    grades = []
    for it, tr in zip(items, traces):
        g = {
            "id": it["id"],
            "bucket": it["bucket"],
            "source": it["source"]["dataset"],
            "question": it["question"],
            "answer": tr.get("answer", ""),
            "error": tr.get("error"),
        }
        if tr.get("error"):
            grades.append(g)
            continue
        g["checks"] = trace_checks(it, tr)
        g["citations"] = citations[it["id"]]
        g["verified"] = None  # set below: judged correct AND a verbatim quote contains the answer
        votes = results[it["id"]]["votes"]
        labels = {m: v["verdict"]["label"] for m, v in votes.items() if v["verdict"]}
        g["grader"] = GRADER_FOR_BUCKET[it["bucket"]]
        g["judge_labels"] = labels
        g["judge_rationales"] = {
            m: v["verdict"]["rationale"] for m, v in votes.items() if v["verdict"]
        }
        g["judge_errors"] = {m: v["error"] for m, v in votes.items() if v["error"]}
        passes = [lbl in PASS_LABELS for lbl in labels.values()]
        g["pass"] = (sum(passes) > len(passes) / 2) if passes else None
        top, top_n = Counter(labels.values()).most_common(1)[0] if labels else (None, 0)
        g["label"] = top if top_n > len(labels) / 2 else "NO_MAJORITY"
        g["unanimous"] = len(set(labels.values())) == 1 and len(labels) == len(votes)
        if g["grader"] == "abstention":
            chit = [v["verdict"]["chitchat"] for v in votes.values() if v["verdict"]]
            g["chitchat"] = sum(chit) > len(chit) / 2 if chit else None
            if it["bucket"] == "nonsense" and g["chitchat"]:
                g["pass"] = False
        gr = results[it["id"]]["grounding"]
        scores = {}
        for m, v in gr.items():
            claims = (v["verdict"] or {}).get("claims") or []
            if claims:
                pts = {"SUPPORTED": 1.0, "PARTIAL": 0.5, "UNSUPPORTED": 0.0}
                scores[m] = sum(pts[c["verdict"]] for c in claims) / len(claims)
        g["grounding"] = {
            m: {
                "score": scores.get(m),
                "claims": (v["verdict"] or {}).get("claims"),
                "error": v["error"],
            }
            for m, v in gr.items()
        }
        g["grounded"] = statistics.mean(scores.values()) if scores else None
        g["agent_cost"] = tr["cost_usd"]
        g["judge_cost"] = sum(v["cost"] for v in votes.values()) + sum(
            v["cost"] for v in gr.values()
        )
        g["seconds"] = tr["seconds"]
        if g["citations"]["supported"] is not None and it["expect"].get("search") is not False:
            g["verified"] = bool(g["pass"]) and g["citations"]["supported"]
        grades.append(g)
    return grades


def safe_verify(answer: str, gold, question: str = "") -> dict:
    try:
        return verify(answer, gold, question)
    except Exception as e:  # network trouble must not sink a whole run
        return {
            "n_quotes": 0,
            "n_valid": 0,
            "quote_validity": None,
            "supported": None,
            "support_match": None,
            "quotes": [],
            "error": f"{type(e).__name__}: {e}",
        }


def recheck(items, traces, grades: list[dict], args) -> list[dict]:
    """Recompute the deterministic metrics (trace checks, citation verification) of a graded run,
    keeping its judge verdicts: no model calls."""
    by_id = {g["id"]: g for g in grades}
    with ThreadPoolExecutor(args.concurrency) as pool:
        futs = {
            pool.submit(
                safe_verify,
                tr.get("answer", ""),
                it["gold_answers"] if GRADER_FOR_BUCKET[it["bucket"]] == "correctness" else None,
                it["question"],
            ): it
            for it, tr in zip(items, traces)
            if not tr.get("error")
        }
        for fut in as_completed(futs):
            it = futs[fut]
            g = by_id[it["id"]]
            g["citations"] = fut.result()
            g["checks"] = trace_checks(it, next(t for t in traces if t["id"] == it["id"]))
            g["verified"] = (
                bool(g["pass"]) and g["citations"]["supported"]
                if g["citations"]["supported"] is not None
                and it["expect"].get("search") is not False
                else None
            )
    return [by_id[it["id"]] for it in items if it["id"] in by_id]


# ----------------------------------------------------------------- report


def _pct(xs):
    xs = [x for x in xs if x is not None]
    return f"{100 * statistics.mean(xs):.0f}%" if xs else "–"


def summarize(grades: list[dict]) -> tuple[list[list[str]], list[str]]:
    header = [
        "bucket",
        "n",
        "pass",
        "CRAG",
        "verif",
        "quote",
        "evid",
        "behav",
        "tools",
        "grnd",
        "agent$",
        "judge$",
        "p50s",
    ]
    rows = []
    groups = {b: [g for g in grades if g["bucket"] == b] for b in BUCKET_ORDER}
    groups["ALL"] = grades
    for b, gs in groups.items():
        if not gs:
            continue
        ok = [g for g in gs if not g.get("error")]
        corr = [g for g in ok if g["grader"] == "correctness"]
        crag = (
            sum((g["label"] == "CORRECT") - (g["label"] == "INCORRECT") for g in corr) / len(corr)
            if corr
            else None
        )
        beh = [g["checks"]["behaviour_ok"] for g in ok if g["checks"]["behaviour_ok"] is not None]
        ver = [g["verified"] for g in ok if g.get("verified") is not None]
        evid = [
            g["checks"]["evidence_retrieved"]
            for g in ok
            if g["checks"]["evidence_retrieved"] is not None
        ]
        rows.append(
            [
                b,
                str(len(gs)),
                f"{sum(bool(g['pass']) for g in ok)}/{len(gs)}",
                f"{crag:+.2f}" if crag is not None else "–",
                f"{sum(ver)}/{len(ver)}" if ver else "–",
                _pct([g["citations"]["quote_validity"] for g in ok]),
                f"{sum(evid)}/{len(evid)}" if evid else "–",
                f"{sum(beh)}/{len(beh)}" if beh else "–",
                f"{statistics.mean(g['checks']['n_tool_calls'] for g in ok):.1f}" if ok else "–",
                _pct([g["grounded"] for g in ok]),
                f"{sum(g['agent_cost'] for g in ok):.2f}",
                f"{sum(g['judge_cost'] for g in ok):.2f}",
                f"{statistics.median(g['seconds'] for g in ok):.1f}" if ok else "–",
            ]
        )
    return rows, header


def write_report(run_dir: Path, grades: list[dict], config: dict) -> None:
    rows, header = summarize(grades)
    t = Table(title=f"{run_dir.name}", header_style="bold")
    for h in header:
        t.add_column(h, justify="left" if h == "bucket" else "right")
    for r in rows:
        t.add_row(*r, style="bold" if r[0] == "ALL" else None)
    console.print(t)

    fails = [g for g in grades if g.get("error") or not g.get("pass")]
    md = [
        f"# Eval run {run_dir.name}\n",
        f"model `{config['model']}` · effort `{config['effort']}` · tools {'off' if config['no_tools'] else 'on'}"
        f" · judges {config['judges']} · grounding judges {config['ground_judges'] or '–'}",
        f"dataset `{config['dataset']}` (sha256 {config['dataset_sha256'][:12]}) · "
        f"prompt sha256 {config['prompt_sha256'][:12]} · git {str(config['git_commit'])[:8]}\n",
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
    ]
    md += ["| " + " | ".join(r) + " |" for r in rows]
    md += [
        "\n**pass** = judge-panel majority (correct / acceptable disambiguation / proper abstention). "
        "**CRAG** = (correct − incorrect)/n on factual buckets. **verif** = correct AND backed by a "
        "Sources quote that occurs verbatim in the live cited article and contains the gold answer "
        "(deterministic; factual questions that need search). **quote** = share of Sources quotes "
        "found verbatim in the cited article. **evid** = gold answer appeared in some tool output "
        "(retrieval vs reasoning failure). **behav** = trace checks from `expect` (searched / no "
        "search / max tool calls). **tools** = tool calls per question. **grnd** = share of answer "
        "claims supported by retrieved text (grounding judge).\n",
        f"## Failures ({len(fails)})\n",
    ]
    for g in fails:
        md.append(f"### {g['id']} — {g.get('label', 'ERROR')}")
        md.append(f"**Q:** {g['question']}\n")
        if g.get("error"):
            md.append(f"Error: `{g['error']}`\n")
            continue
        md.append(f"**A:** {g['answer'][:800]}\n")
        md.append(
            f"judges: {g['judge_labels']} · checks: {g['checks']['behaviour']} · "
            f"tools: {g['checks']['n_tool_calls']}"
        )
        for m, r in g["judge_rationales"].items():
            md.append(f"- *{m}*: {r}")
        md.append("")
    (run_dir / "summary.md").write_text("\n".join(md), encoding="utf-8")


# ----------------------------------------------------------------- main


def git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except Exception:
        return None


def git_dirty() -> bool | None:
    """True if tracked source files differ from git_commit (the run used uncommitted code)."""
    try:
        out = subprocess.check_output(
            [
                "git",
                "status",
                "--porcelain",
                "--untracked-files=no",
                "src",
                "evals",
                "pyproject.toml",
            ],
            cwd=ROOT,
            text=True,
        )
        return bool(out.strip())
    except Exception:
        return None


def sha(s: str | bytes) -> str:
    return hashlib.sha256(s.encode() if isinstance(s, str) else s).hexdigest()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--dataset", default="evals/datasets/val.jsonl")
    p.add_argument("--buckets", help="comma-separated bucket names")
    p.add_argument(
        "--exclude-source",
        action="append",
        default=[],
        help="skip items from this source dataset (e.g. handwritten)",
    )
    p.add_argument("--ids", help="comma-separated item ids")
    p.add_argument("--limit", type=int)
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--effort", default=DEFAULT_EFFORT)
    p.add_argument("--no-tools", action="store_true", help="baseline: same model, no tools")
    p.add_argument("--prompt", default="prompts.jinja", help="system prompt template in src/")
    # Single judge by default: on v1 + baseline (116 verdicts) the 3-judge panel was unanimous on
    # 114 and Opus was never in the minority. Pass "opus,sonnet,haiku" for a panel.
    p.add_argument("--judges", default="opus")
    p.add_argument("--ground-judges", default="opus")
    p.add_argument("--concurrency", type=int, default=6)
    p.add_argument("--label", default="run")
    p.add_argument(
        "--regrade", help="existing run dir: re-grade its traces without calling the agent"
    )
    p.add_argument(
        "--recheck",
        help="existing run dir: recompute deterministic metrics only, "
        "keeping its judge verdicts (free)",
    )
    args = p.parse_args()

    ds_path = ROOT / args.dataset
    items = load_items(ds_path)
    if args.buckets:
        items = [it for it in items if it["bucket"] in args.buckets.split(",")]
    if args.exclude_source:
        items = [it for it in items if it["source"]["dataset"] not in args.exclude_source]
    if args.ids:
        items = [it for it in items if it["id"] in args.ids.split(",")]
    items = items[: args.limit] if args.limit else items
    if not items:
        sys.exit("no items selected")

    client = anthropic.Anthropic(max_retries=6)
    if args.recheck:
        run_dir = Path(args.recheck)
        saved = {t["id"]: t for t in map(json.loads, (run_dir / "traces.jsonl").open())}
        old = [json.loads(l) for l in (run_dir / "grades.jsonl").open()]
        items = [it for it in items if it["id"] in saved]
        grades = recheck(items, [saved[it["id"]] for it in items], old, args)
        with (run_dir / "grades.jsonl").open("w", encoding="utf-8") as f:
            for g in grades:
                f.write(json.dumps(g, ensure_ascii=False) + "\n")
        write_report(run_dir, grades, json.loads((run_dir / "config.json").read_text()))
        return
    if args.regrade:
        run_dir = Path(args.regrade)
        saved = {t["id"]: t for t in map(json.loads, (run_dir / "traces.jsonl").open())}
        items = [it for it in items if it["id"] in saved]
        traces = [saved[it["id"]] for it in items]
        config = json.loads((run_dir / "config.json").read_text())
        config.update(judges=args.judges, ground_judges=args.ground_judges)
    else:
        run_dir = ROOT / "runs" / f"{datetime.now():%Y%m%d-%H%M%S}_{args.label}"
        run_dir.mkdir(parents=True)
        prompt = render_system_prompt(args.prompt)
        config = {
            "label": args.label,
            "model": args.model,
            "effort": args.effort,
            "prompt_template": args.prompt,
            "no_tools": args.no_tools,
            "judges": args.judges,
            "ground_judges": args.ground_judges,
            "dataset": args.dataset,
            "dataset_sha256": sha(ds_path.read_bytes()),
            "item_ids": [it["id"] for it in items],
            "prompt_sha256": sha(prompt),
            "system_prompt": prompt,
            "git_commit": git_commit(),
            "git_dirty": git_dirty(),
            "argv": sys.argv[1:],
            "started_at": datetime.now().isoformat(timespec="seconds"),
        }
        (run_dir / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False))
        console.print(f"[bold]{len(items)} items[/] → {run_dir.relative_to(ROOT)}")
        t0 = time.perf_counter()
        traces = run_items(items, args, run_dir, client)
        console.print(f"agent done in {time.perf_counter() - t0:.0f}s")

    grades = grade(items, traces, args, client)
    with (run_dir / "grades.jsonl").open("w", encoding="utf-8") as f:
        for g in grades:
            f.write(json.dumps(g, ensure_ascii=False) + "\n")
    write_report(run_dir, grades, config)
    console.print(f"report: {(run_dir / 'summary.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
