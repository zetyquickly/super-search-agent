# Wikipedia QA agent

Claude answers questions using live English Wikipedia through two tools, `search_wikipedia` and `read_pages`, and an eval suite measures how well it does.

## Start here

| Document | What it is |
|---|---|
| **[Video (~5 min)](https://youtu.be/JyBc1F5Axts)** | **Walkthrough of the design, a live demo, and the eval results.** |
| **[WRITEUP.md](WRITEUP.md)** | **The design doc.** Prompt approach, eval design, results, iterations, limitations, and how I used AI. |
| [evals/REPORT.md](evals/REPORT.md) | Full eval results: every version, per-group numbers, metric definitions. |
| [evals/README.md](evals/README.md) | How the eval set is built, its sources, and how gold answers were reviewed. |
| [transcripts/](transcripts/) | Claude Code transcripts, with API keys and emails redacted. |

**My starting notes.** I wrote these myself, before and during development, as the base for the project:

| Note | What it is |
|---|---|
| [DESIGN.md](DESIGN.md) | Top-level goals and the time budget |
| [EVAL_DIMENSIONS.md](EVAL_DIMENSIONS.md) | The five quality dimensions the eval suite measures |
| [PIPELINE.md](PIPELINE.md) | The intended user experience: search, read, answer, judge |
| [BAD_RESPONSES.md](BAD_RESPONSES.md) | A logged bad response that became an eval group and a prompt fix |

## Setup

Requirements: Python 3.12, [uv](https://docs.astral.sh/uv/) and an Anthropic API key.

```bash
uv sync
cp .env.example .env        # then set ANTHROPIC_API_KEY in .env
```

Wikipedia asks automated clients to identify themselves. A default User-Agent is built in; to use your own, set `WIKIPEDIA_USER_AGENT` in `.env` (see `.env.example`).

## Run

```bash
uv run python src/agent.py --demo                                    # sample questions, one per behaviour
uv run python src/agent.py "who was the first emperor in star wars"  # one question
uv run python src/agent.py                                           # interactive mode
uv run python src/agent.py -v "..."                                  # also show tool outputs
```

Each answer shows a live trace of the tool calls and ends with **search used: yes / no**.

## Evaluate

```bash
uv sync --group eval                                   # only needed to rebuild datasets
uv run python evals/build_dataset.py                   # rebuild the val split (byte-identical)
uv run python src/evaluation.py --label my-run         # agent + Opus judge on 71 val questions
uv run python src/evaluation.py --label base --no-tools --prompt prompts_baseline_cited.jinja
uv run python src/evaluation.py --regrade runs/<dir>   # re-score saved traces, no agent calls
```

Each run writes `runs/<timestamp>_<label>/`, which holds `summary.md`, `traces.jsonl`, `grades.jsonl` and `config.json`. A full val run costs about $5 (agent plus judge).

## Models

- **Agent:** Claude Opus 5.5 (`claude-opus-5-5`, `medium` effort)
- **Judge:** Claude Opus 5.5, a single judge. A three-model panel is available with `--judges opus,sonnet,haiku`.

## Layout

```
src/agent.py          agent loop and CLI
src/tools.py          search_wikipedia / read_pages (MediaWiki API), tool schemas
src/prompts.jinja     system prompt
src/schemas.py        pydantic models: tool inputs, eval items
src/judges.py         judge rubrics and verdict models
src/citations.py      deterministic quote verifier
src/evaluation.py     eval harness
evals/                datasets, sources, gold review, report
runs/                 saved eval runs
```
