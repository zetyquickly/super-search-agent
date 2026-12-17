# Eval set

`datasets/val.jsonl` (58 items) is used while improving the prompt. `datasets/test.jsonl` (30 items, drawn from the same sources with no overlap) is held out and run only once, at the end.

```bash
uv run python evals/build_dataset.py               # rebuild val; identical bytes every time
uv run python evals/build_dataset.py --split test
```

## Buckets (val)

| Bucket | n | What it tests | Sources |
|---|---|---|---|
| no_search | 8 | Answers stable common knowledge without calling tools | hand-written |
| control | 8 | Plain single-hop factual QA. Built so models do badly from memory alone. | SimpleQA Verified |
| freshness | 8 | Facts that changed after the model's training data, so it must search | FreshQA (fast/slow-changing, 2025–26) + hand-written 2026 events |
| multihop | 10 | Chains of 2+ facts: search, read, search again | Bamboogle, FRAMES (2–3 articles, no tables) |
| ambiguity | 8 | Ambiguous names, with or without a cue in the question that settles the meaning | AmbigDocs (2 meanings) + hand-written Mercury/Jaws/Apple |
| deep_page | 4 | The answer is past `read_pages`' 20k-character cap | hand-written, with the character position recorded |
| abstention | 8 | False premises and details that were never recorded | FreshQA false-premise + hand-written |
| nonsense | 4 | Non-questions and invented entities: no chit-chat, no made-up answers | hand-written (incl. the BAD_RESPONSES.md case) |

## Reproducibility and provenance

- **Pinned sources.** Each Hugging Face source is pinned to a commit and checked against a sha256 (`SOURCES` in `build_dataset.py`). FreshQA lives in a Google Sheet that is edited in place, so a dated copy is committed under `sources/`.
- **Sampling.** Each (bucket, source) pair is shuffled with its own seed (`"{seed}|{bucket}|{source}"`), so changing one quota never reshuffles another. `val` takes the first *k* items of the shuffled order and `test` the next *k*.
- **Provenance on every item.** Each item's `source` field records the dataset, HF revision, file, original row id, license and citation. Hand-written items record `author` and `reviewed_by_human`.
- **Manifest.** `datasets/<split>.manifest.json` records the seed, counts, the sha256 of every input and of the output, the builder's git commit, and any items still awaiting a gold check.

## Gold review

Answers taken from datasets can be out of date on live Wikipedia. Each check is logged in `gold_review.jsonl` with the date and a quote from the article:

- **confirmed:** the gold answer still holds.
- **updated:** a new gold answer replaced the old one (e.g. the latest Disney animated film is now *Hexed*, not *Zootopia 2*).
- **excluded:** the item was dropped, with the reason. The next item in the shuffled order takes its place.

Hand-written answers that depend on current events quote their Wikipedia evidence in `handwritten.jsonl`.

Decisions made during review:
- **MuSiQue dropped.** Its auto-composed questions are often ungrammatical.
- **CRAG not used.** It stores one 1–3 MB file per question and is licensed CC-BY-NC.
- **Questions needing table lookups avoided.** The MediaWiki plain-text endpoint drops tables, so the agent cannot see those answers.

## Licenses

SimpleQA Verified (MIT), FRAMES (Apache-2.0), AmbigDocs (Apache-2.0), FreshQA (Apache-2.0). The Bamboogle HF mirror has no license listed; the original comes from the MIT-licensed Self-Ask repo. Please cite the original papers (the `citation` field on each item).
