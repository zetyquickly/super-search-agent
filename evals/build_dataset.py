"""Build the frozen eval set from pinned public datasets + hand-written items.

Reproducibility:
  * every source is pinned (HF revision or a committed snapshot) and checked against a sha256;
  * each (bucket, source) pair is sampled with its own RNG seeded by "{seed}|{bucket}|{source}",
    so changing one bucket's quota never reshuffles another;
  * a split takes a disjoint window of that permutation (val = first k, test = next k);
  * every item carries its provenance (dataset, revision, file, row id, license).

Usage:
    uv run python evals/build_dataset.py              # -> evals/datasets/val.jsonl (+ manifest)
    uv run python evals/build_dataset.py --split test # disjoint held-out sample (no hand-written items)
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import random
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).parent
CACHE = ROOT / "cache"
OUT = ROOT / "datasets"
HANDWRITTEN = ROOT / "handwritten.jsonl"
# Manual review log: per sampled item, "confirmed" / "updated" (new gold + evidence) / "excluded" (+ reason).
# Excluded items are skipped and the next item in the seeded permutation takes their place.
GOLD_REVIEW = ROOT / "gold_review.jsonl"
SEED = 20261216

HF = "https://huggingface.co/datasets/{hf_id}/resolve/{revision}/{file}"
SOURCES = {
    "simpleqa_verified": dict(
        hf_id="google/simpleqa-verified",
        revision="0dc97e0d28d8233463e005cdc4475cc2a13ba2dc",
        file="simpleqa_verified.csv",
        license="MIT",
        sha256="b5db21155444763543fe31b67e7cf28ce2bb225742a5b889421c5f182e2f92f5",
        citation="Haas et al. 2025, SimpleQA Verified",
    ),
    "bamboogle": dict(
        hf_id="chiayewken/bamboogle",
        revision="5787baaae24a33baee4cf57a4cc743e8a02cd548",
        file="data/test-00000-of-00001-fd9def31e0acf72c.parquet",
        license="unspecified on HF card (Self-Ask repo is MIT)",
        sha256="0a2dfaac73a9e604dc2b1a84b612550e09dbe92dcea652b83102af6d267c1270",
        citation="Press et al. 2022, Measuring and Narrowing the Compositionality Gap (Self-Ask)",
    ),
    "frames": dict(
        hf_id="google/frames-benchmark",
        revision="58d9fb6330f3ab1316d1eca12e5e8ef23dcc22ef",
        file="test.tsv",
        license="Apache-2.0",
        sha256="4255093c93b595b5b04c7c8dde290b48ec87d72ca0fb0b760d9dd02740d669ff",
        citation="Krishna et al. 2024, Fact, Fetch, and Reason (FRAMES)",
    ),
    "musique": dict(
        hf_id="dgslibisey/MuSiQue",
        revision="c8f4f8c9465fb69d31a8eae894c3fd509c4ca321",
        file="musique_ans_v1.0_dev.jsonl",
        license="unspecified on HF card (original release CC-BY-4.0)",
        sha256="15fa63794d18a94ce12411aca6e2327e65b6e83b0b1490efab3f1962e48abf3b",
        citation="Trivedi et al. 2022, MuSiQue",
    ),
    "ambigdocs": dict(
        hf_id="yoonsanglee/AmbigDocs",
        revision="19d318a5e6717f63b9b864aa804bc57f69e824df",
        file="dev.json",
        license="Apache-2.0",
        sha256="43ab72b880337fac6442ea04accbda38d6a8e785eb2db4970585fac7ae775d68",
        citation="Lee et al. 2024, AmbigDocs",
    ),
    "freshqa": dict(
        # The upstream Google Sheet is edited in place, so a dated copy is committed.
        local="sources/freshqa_snapshot_2026-12-16.csv",
        license="Apache-2.0",
        original_url="https://docs.google.com/spreadsheets/d/1_8mi-yuK30mvoDJu1KQXD6ODem7MKMcIgVAwDSzJkjM",
        sha256="3769244f66bb2666fe5160c8cc235339b7c54c61fc88d360995aa91d4c904789",
        citation="Vu et al. 2023, FreshLLMs (FreshQA), sheet version of 2026-04-21",
    ),
}

# (bucket, source) -> items per split. Hand-written items are added on top (val only).
QUOTAS = {
    ("control", "simpleqa_verified"): 8,
    ("freshness", "freshqa"): 4,
    ("multihop", "bamboogle"): 5,
    ("multihop", "frames"): 5,
    # MuSiQue (pool_musique) was reviewed and dropped: its composed questions are often
    # ungrammatical ("...the film named after the city where Slavko Šurdonja?").
    ("ambiguity", "ambigdocs"): 4,
    ("abstention", "freshqa"): 4,
}


# ------------------------------------------------------------------ source loading


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def source_path(name: str) -> Path:
    s = SOURCES[name]
    if "local" in s:
        path = ROOT / s["local"]
    else:
        path = CACHE / s["hf_id"].replace("/", "__") / s["file"].split("/")[-1]
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            url = HF.format(**s)
            print(f"  downloading {url}")
            urllib.request.urlretrieve(url, path)
    digest = _sha256(path)
    if digest != s["sha256"]:
        raise SystemExit(f"sha256 mismatch for {name}: {digest} != {s['sha256']}")
    return path


def wiki_title(url: str) -> str | None:
    u = urlparse(url.strip())
    if not u.netloc.endswith("wikipedia.org") or not u.path.startswith("/wiki/"):
        return None
    return unquote(u.path[len("/wiki/") :]).replace("_", " ")


def wiki_titles(urls) -> list[str]:
    out = []
    for url in urls:
        t = wiki_title(url)
        if t and t not in out:
            out.append(t)
    return out


def provenance(name: str, row_id) -> dict:
    s = SOURCES[name]
    keys = ("hf_id", "revision", "file", "local", "original_url", "license", "citation")
    return {"dataset": name, "row_id": row_id, **{k: s[k] for k in keys if k in s}}


# ------------------------------------------------------------------ pools
# Each pool returns (row_id, item_without_split) for every row that passes the bucket filter,
# sorted by row_id so the permutation only depends on the seed.


def pool_simpleqa(bucket):
    rows = csv.DictReader(source_path("simpleqa_verified").open(encoding="utf-8"))
    for r in rows:
        urls = r["urls"].split(",")
        titles = wiki_titles(urls)
        if not titles or r["multi_step"] == "True" or r["requires_reasoning"] == "True":
            continue
        yield int(r["original_index"]), dict(
            question=r["problem"],
            gold_answers=[r["answer"]],
            gold_titles=titles,
            expect={"search": None},
            meta={"topic": r["topic"], "answer_type": r["answer_type"]},
            gold_as_of="SimpleQA Verified (2025)",
        )


def _freshqa_rows():
    lines = list(csv.reader(source_path("freshqa").open(encoding="utf-8")))
    header = lines[2]  # two banner rows precede the header
    for row in lines[3:]:
        r = dict(zip(header, row))
        if r.get("split") == "TEST":  # DEV is reserved by the authors for few-shot prompts
            yield r


def pool_freshqa(bucket):
    for r in _freshqa_rows():
        answers = [r[f"answer_{i}"].strip() for i in range(10) if r.get(f"answer_{i}", "").strip()]
        titles = wiki_titles(r["source"].split())
        if not answers or not titles:  # keep Wikipedia-sourced items only
            continue
        meta = {
            k: r[k]
            for k in ("fact_type", "effective_year", "next_review", "num_hops", "false_premise")
        }
        if bucket == "freshness":
            ok = (
                r["false_premise"] == "FALSE"
                and r["num_hops"] == "one-hop"
                and r["fact_type"] in ("fast-changing", "slow-changing")
                and r["effective_year"] in ("2025", "2026")
            )
            expect = {"search": True}
            needs_check = True  # gold is from April 2026; may have changed since
        else:  # abstention: false-premise questions
            ok = r["false_premise"] == "TRUE" and r["fact_type"] in (
                "never-changing",
                "slow-changing",
            )
            expect = {"abstain": True, "max_tool_calls": 2}
            needs_check = r["fact_type"] == "slow-changing"
        if ok:
            yield int(r["id"]), dict(
                question=r["question"],
                gold_answers=answers,
                gold_titles=titles,
                expect=expect,
                meta=meta,
                gold_as_of="2026-04-21 (FreshQA sheet)",
                needs_gold_recheck=needs_check,
            )


def pool_bamboogle(bucket):
    import pyarrow.parquet as pq

    for i, r in enumerate(pq.read_table(source_path("bamboogle")).to_pylist()):
        yield i, dict(
            question=r["Question"],
            gold_answers=[r["Answer"]],
            gold_titles=[],
            expect={"search": True, "min_searches": 2},
            meta={},
            gold_as_of="Bamboogle (2022)",
        )


def pool_frames(bucket):
    rows = csv.DictReader(source_path("frames").open(encoding="utf-8"), delimiter="\t")
    for r in rows:
        links = ast.literal_eval(r["wiki_links"])
        rtypes = r["reasoning_types"]
        # 2-3 articles, no table lookups: failures should reflect the agent, not question difficulty.
        if not 2 <= len(links) <= 3 or "Tabular" in rtypes:
            continue
        yield int(r[""]), dict(
            question=r["Prompt"].strip(),
            gold_answers=[r["Answer"]],
            gold_titles=wiki_titles(links),
            expect={"search": True, "min_searches": 2},
            meta={"reasoning_types": rtypes},
            gold_as_of="FRAMES (2024)",
        )


def pool_musique(bucket):
    for line in source_path("musique").open(encoding="utf-8"):
        r = json.loads(line)
        hop = r["id"].split("__")[0]
        if hop not in ("3hop1", "4hop1"):  # linear chains of 3-4 hops
            continue
        paras = r["paragraphs"]
        titles = []
        for step in r["question_decomposition"]:
            t = paras[step["paragraph_support_idx"]]["title"]
            if t not in titles:
                titles.append(t)
        yield r["id"], dict(
            question=r["question"],
            gold_answers=[r["answer"], *r["answer_aliases"]],
            gold_titles=titles,
            expect={"search": True, "min_searches": 2},
            meta={
                "hops": hop,
                "decomposition": [
                    {"q": s["question"], "a": s["answer"]} for s in r["question_decomposition"]
                ],
            },
            gold_as_of="MuSiQue (2018 Wikipedia)",
        )


def pool_ambigdocs(bucket):
    for r in json.load(source_path("ambigdocs").open(encoding="utf-8")):
        docs = r["documents"]
        if len(docs) != 2 or any(len(d["answer"]) > 40 for d in docs):
            continue
        senses = {d["title"]: d["answer"] for d in docs}
        yield r["qid"], dict(
            question=r["question"],
            gold_answers=[f"{a} ({t})" for t, a in senses.items()],
            gold_titles=list(senses),
            expect={"cue": "none", "senses": senses},
            meta={"ambiguous_entity": r["ambiguous_entity"]},
            gold_as_of="AmbigDocs (Wikipedia 2023)",
        )


POOLS = {
    "simpleqa_verified": pool_simpleqa,
    "freshqa": pool_freshqa,
    "bamboogle": pool_bamboogle,
    "frames": pool_frames,
    "musique": pool_musique,
    "ambigdocs": pool_ambigdocs,
}


# ------------------------------------------------------------------ build


def load_review() -> dict[str, dict]:
    if not GOLD_REVIEW.exists():
        return {}
    return {r["id"]: r for r in map(json.loads, GOLD_REVIEW.open(encoding="utf-8")) if r}


def sample(bucket: str, source: str, k: int, split: str, seed: int, review: dict) -> list[dict]:
    pool = sorted(POOLS[source](bucket), key=lambda x: str(x[0]))
    rng = random.Random(f"{seed}|{bucket}|{source}")
    order = list(range(len(pool)))
    rng.shuffle(order)
    kept, n_excluded = [], 0
    for i in order:  # walk the permutation, skipping reviewed-out items
        row_id, item = pool[i]
        item_id = f"{bucket}-{source}-{row_id}"
        r = review.get(item_id, {})
        if r.get("status") == "excluded":
            n_excluded += 1
            continue
        if r.get("status") in ("confirmed", "updated"):
            item = {
                **item,
                "needs_gold_recheck": False,
                "meta": {
                    **item["meta"],
                    "gold_review": {k_: v for k_, v in r.items() if k_ != "id"},
                },
            }
            if r["status"] == "updated":
                item["gold_answers"], item["gold_as_of"] = r["gold_answers"], r["checked_on"]
        kept.append(
            {
                "id": item_id,
                "split": split,
                "bucket": bucket,
                **item,
                "source": provenance(source, row_id),
            }
        )
        if len(kept) == 2 * k:
            break
    items = {"val": kept[:k], "test": kept[k : 2 * k]}[split]
    print(
        f"  {bucket:<11} {source:<18} {len(items):>2} of {len(pool):>5} eligible"
        f"{f'  ({n_excluded} excluded by review)' if n_excluded else ''}"
    )
    return items


def handwritten(split: str) -> list[dict]:
    if split != "val":
        return []
    items, review = [], load_review()
    for line in HANDWRITTEN.open(encoding="utf-8"):
        r = json.loads(line)
        if review.get(r["id"], {}).get("status") == "excluded":
            continue
        items.append(
            {
                "id": r["id"],
                "split": split,
                "bucket": r["bucket"],
                "question": r["question"],
                "gold_answers": r["gold_answers"],
                "gold_titles": r["gold_titles"],
                "expect": r["expect"],
                "meta": {k: r[k] for k in ("evidence", "notes") if r.get(k)},
                "gold_as_of": r["evidence"]["checked_on"] if r.get("evidence") else "stable",
                "source": {
                    "dataset": "handwritten",
                    "row_id": r["id"],
                    "file": HANDWRITTEN.name,
                    "author": r["author"],
                    "reviewed_by_human": r["reviewed_by_human"],
                },
            }
        )
    print(f"  {'(various)':<11} {'handwritten':<18} {len(items):>2}")
    return items


def git_commit() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL, text=True
        ).strip()
    except Exception:
        return None


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--split", choices=["val", "test"], default="val")
    p.add_argument("--seed", type=int, default=SEED)
    args = p.parse_args()

    print(f"building split={args.split} seed={args.seed}")
    review = load_review()
    items = [
        it
        for (bucket, source), k in QUOTAS.items()
        for it in sample(bucket, source, k, args.split, args.seed, review)
    ]
    items += handwritten(args.split)
    order = [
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
    items.sort(key=lambda it: (order.index(it["bucket"]), it["id"]))

    OUT.mkdir(exist_ok=True)
    out = OUT / f"{args.split}.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False, sort_keys=True) + "\n")

    counts: dict = {}
    for it in items:
        counts.setdefault(it["bucket"], {}).setdefault(it["source"]["dataset"], 0)
        counts[it["bucket"]][it["source"]["dataset"]] += 1
    manifest = {
        "split": args.split,
        "seed": args.seed,
        "n_items": len(items),
        "counts": counts,
        "dataset_sha256": _sha256(out),
        "sources": {k: {kk: v for kk, v in s.items()} for k, s in SOURCES.items()},
        "handwritten_sha256": _sha256(HANDWRITTEN) if args.split == "val" else None,
        "gold_review_sha256": _sha256(GOLD_REVIEW) if GOLD_REVIEW.exists() else None,
        "needs_gold_recheck": [it["id"] for it in items if it.get("needs_gold_recheck")],
        "builder_git_commit": git_commit(),
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (OUT / f"{args.split}.manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        f"wrote {len(items)} items -> {out.relative_to(ROOT.parent)}  sha256={manifest['dataset_sha256'][:12]}…"
    )


if __name__ == "__main__":
    main()
