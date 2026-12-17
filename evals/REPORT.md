# Eval report: current state (2026-12-16, v4)

All results are on the **val** split, a 71-question development set. The held-out **test** split (30 questions) has not been run.

- **Agent:** Claude Opus 5.5, `medium` effort, Wikipedia tools.
- **Baseline:** the same model and effort, with no tools and a plain prompt.

## 1. Agent versions

| Version | Tools | Prompt (`src/prompts.jinja`) |
|---|---|---|
| **v1** | `search_wikipedia`: top 5 results with lead excerpts. `read_pages`: plain text, **first 20k characters only**. | When to search, query phrasing, multi-hop, ambiguity, refusing to answer, inline `[Title]` citations, no chit-chat |
| **v2** | `read_pages` reads the rendered article, so **infobox fields and tables** come through as text. Long pages return lead, table of contents, and the sections that best match `focus` (BM25) | v1 + flag ambiguity even when answering from memory + use `focus`, tables are available |
| **v3** | Same as v2 | v2 + a **`Sources` block**: `- [Title] "verbatim quote"` copied from the tool output |
| **v4** | Same as v2, plus Wikipedia request limiting (at most 2 requests in flight; backs off and retries on 429/503) | v3 + a top-level **`<no_chat>`** rule: greetings, small talk and gibberish get one fixed line and no search |

## 2. Eval set (`evals/`)

`build_dataset.py` builds identical files on every run:
- **Pinned sources:** each source is pinned to a Hugging Face commit and a sha256. FreshQA lives in a Google Sheet that is edited in place, so a dated copy is committed.
- **Seeded sampling:** each (group, source) pair has its own seed. The `val` and `test` splits take disjoint slices.
- **Provenance:** every question records its dataset, revision, row, license and citation.
- **Gold review:** `gold_review.jsonl` logs each answer check as confirmed, updated or excluded, with a Wikipedia quote and date. Hand-written questions (`handwritten.jsonl`) carry an evidence quote and are marked `claude-draft`, `reviewed_by_human: false`.

| Group | n | Tests | Source |
|---|---|---|---|
| no_search | 8 | Answers stable common knowledge without tools | hand-written |
| control | 8 | Plain factual questions built to be hard from memory alone | SimpleQA Verified |
| freshness | 9 | Facts after the model's training data | FreshQA (answers re-checked) + hand-written 2026 events |
| multihop | 10 | Chains of facts across articles | Bamboogle 5, FRAMES 5 |
| **fresh_multihop** | 5 | A chain whose middle entity is after the training data | hand-written |
| **table_lookup** | 5 | The answer exists only in an infobox or table | hand-written |
| ambiguity | 8 | Ambiguous names, with or without a cue in the question | AmbigDocs 4 + hand-written 4 |
| deep_page | 6 | The answer is past 20k characters of the article | hand-written |
| abstention | 8 | False premises; details nobody recorded | FreshQA 4 + hand-written 4 |
| nonsense | 4 | Greetings, gibberish, invented entities | hand-written |

How the set was curated:
- **Groups in bold were filtered against the baseline:** a question was kept only if the no-tools baseline failed it. 13 of the 14 candidates were kept; the Nagoya Castle question was dropped because the baseline knew it.
- **MuSiQue dropped:** its auto-composed questions are ungrammatical.
- **CRAG not used:** one 1–3 MB file per question, and a non-commercial license.
- **Questions on tables in plain-text-only sources avoided.**
- **2 FreshQA questions excluded:** an ill-posed count and a relative date.
- **1 FreshQA answer updated:** *Zootopia 2* → *Hexed*.

## 3. Pipeline (`src/evaluation.py`)

- The agent answers 6 questions at a time. Every answer and tool call is saved to `traces.jsonl`.
- `--regrade` re-scores saved traces without calling the agent again.
- Each run writes `config.json`, which holds the prompt text and its sha256, the dataset sha256, the model, the judges and the git commit.

### Metrics

| Metric | Kind | Definition |
|---|---|---|
| **pass** | LLM judge | Correct (SimpleQA-style rubric), an acceptable handling of an ambiguous name, or a proper refusal, depending on the group. Nonsense questions also fail if the reply is chit-chat. |
| **CRAG** | LLM judge | (correct − incorrect) / n on factual questions; declining scores 0, not −1 |
| **verif** | deterministic + judge | Judged correct **and** at least one Sources quote occurs **verbatim in the live cited article** and contains the gold answer. Counted on the 43 factual questions that need search. |
| **quote** | deterministic | Share of Sources quotes found verbatim in the cited article (`src/citations.py`) |
| **evid** | deterministic | The gold answer appeared in some tool output. This separates a retrieval miss from a reasoning error. |
| **behav** | deterministic | The expected behaviour: searched / did not search / stayed within a maximum number of tool calls |
| **tools** | deterministic | Tool calls per question |
| **grnd** | LLM judge | Share of claims in the answer that the retrieved text supports |
| cost, p50 | measured | Cost from API usage, including the prompt cache; median seconds per question |

**How the verifier matches quotes:**
- It fetches each cited article itself, from the rendered page (including tables and infobox) plus the plain-text extract. It does not reuse what the agent's tools returned.
- Case, accents, punctuation and footnote markers are ignored. The words and their order must match.
- Quotes must be at least 3 words. A shorter quote counts only if it is an entire table cell, and it can only add to a full-length quote, never carry the evidence alone.
- **Matching the gold answer inside the verified quotes (v4)** tries three tests in order, and each answer records which one matched:
  1. **exact:** the gold answer appears as a phrase.
  2. **tokens:** every content word of every gold part appears, so dates in any format and ordinals stripped ("2976th" → "2976") still match.
  3. **surname:** a person's name matched by its last word ("Halzen"). This is not allowed when the surname already appears in the question, so "Lawrence Washington" can't match on "Washington" in a question about George Washington.

  The "evid" check, which looks for the gold answer in the long tool outputs, keeps the strict exact test.

**Judges:**
- **v1 runs:** a panel of Opus, Sonnet and Haiku 5.5. It was unanimous on 114 of 116 verdicts, and Opus was never outvoted.
- **v2 onward:** a single **Opus 5.5** judge for correctness and grounding. The panel is available with `--judges opus,sonnet,haiku`.
- Judges return structured JSON and have no refusal fallback, so a verdict always comes from the named model.
- Fable 5.2 is never used as a judge.

## 4. Results

### 4.1 Sanity tier: correctness

| Run | n | pass | CRAG | Agent $ | Judge $ | p50 s |
|---|---|---|---|---|---|---|
| baseline (no tools) | 58 | 42 | +0.61 | 0.35 | 0.49 | 3.0 |
| **v1** | 58 | **55** | **+0.92** | 1.61 | 1.07 | 5.2 |
| baseline (no tools) | 71 | 43 | +0.47 | 0.41 | 0.38 | 2.8 |
| **v2** | 71 | **69** | **+0.96** | 2.32 | 1.91 | 6.0 |
| **v3** | 71 | **69** | **+0.96** | 2.74 | 2.13 | 6.6 |
| **v4** | 71 | **69** | **+0.96** | 2.70 | 2.19 | 5.9 |

Per group, v3 against the baseline on 71 questions:

| Group | v3 | Baseline |
|---|---|---|
| no_search | 8/8 | 8/8 |
| control | 8/8 | 6/8 |
| freshness | 9/9 | 3/9 |
| multihop | 10/10 | 9/10 |
| fresh_multihop | 5/5 | 0/5 |
| table_lookup | 5/5 | 0/5 |
| ambiguity | 8/8 | 4/8 |
| deep_page | 5/6 | 3/6 |
| abstention | 8/8 | 8/8 |
| nonsense | 3/4 | 2/4 |

### 4.2 Verifiable-citation tier

Both sides get the same Sources instruction. The baseline has to quote from memory.

| Run | Quotes verbatim on Wikipedia | Correct and verified (of 43) |
|---|---|---|
| baseline + cited prompt | 18/51 (35%) | 4 |
| **v3** | **122/123 (99%)** | **39**; 33 with the stricter v3 matcher |
| **v4** | 99% | **38** |

Both runs were re-scored with the v4 matcher using `--recheck`, which reuses the saved judge verdicts at no cost. v3's 39 verified answers matched 33 exact, 4 on tokens and 2 on surname.

v3's 4 unverified questions break down as:
- 2 Bamboogle questions answered from memory without searching, so there are no quotes;
- 1 FRAMES question whose gold answer is a full sentence;
- 1 deep-page question; the remaining Panama Canal question failed the correctness judge, not the verifier.

The baseline's 4 verified answers are famous sentences it reproduced from memory: Eiffel Tower, Titanic, the US president, and one SimpleQA item. The rest of its quotes were invented or paraphrased.

### 4.3 What changed between versions

**v1 → v2** (on the 58 questions both ran): +3 fixed, −2 broke.
- **Fixed:**
  - Bell 430 length: infobox/table now visible.
  - 1977 Blazers "#3": roster table now visible.
  - "Who founded Apple?": ambiguity now flagged.
- **Broke:**
  - Panama Canal: the fuller page gives two record holders, so the question needs review.
  - "salam aleykumov": the agent chats back.
- **Grounding:** 0.84 → 0.91. The Eiffel Tower and Titanic answers went from 0.44 to 1.00 because `focus` now retrieves their evidence.

**v2 → v3:** correctness is unchanged and the quotes are now verifiable. Cost rose 18% and median time 0.6 s.

### 4.4 v4 check (`runs/20261216-181212_v4-check`, 18 questions)

The set: all 4 nonsense inputs, a mix of normal questions, and v3's unverified questions.

- **18/18 pass.**
- **Nonsense 4/4.** Greetings and gibberish get the fixed line with 0 tool calls. The invented treaty is searched twice and reported as not found.
- **The no-chat rule doesn't over-apply:** no_search, ambiguity and abstention questions are all answered normally.
- **Verified 6/8.** The misses are the known memory-answered Bamboogle question and the full-sentence FRAMES gold answer.

### 4.5 Full v4 run (`runs/20261216-181342_v4`, commit `cf03882`, clean tree)

**69/71 correct, CRAG +0.96, verified 38/43, nonsense 4/4.** This is statistically the same as v3, with the chit-chat fix confirmed.

**v3 → v4 changes:**
- **Fixed:** `nonsense-01` ("salam aleykumov").
- **Broke:** `ambiguity-02`, a real agent error. It answered from memory with no search and gave the right °C but a wrong K (673.88 instead of 629.88).
- **3 verified-by-quote flips,** all run-to-run variation:
  - Berber year: the quotes didn't contain the year this time.
  - Bamboogle Washington question: the agent searched this time, so it became verified.
  - Jaulín: the infobox quote `"• Total: 305"` is too short to carry the evidence alone.

The Jaulín case shows the short-quote rule is too strict for infobox label–value lines.

**Takeaway:** a single run of 71 questions moves by about ±2 between runs.

### 4.6 Multi-hop behaviour (`runs/multihop_traces.md`)

- **19 genuine chains**, where a later call looks up an entity found in an earlier tool output: 5 in v1, 6 in v2, 8 in v3.
- **Every fresh_multihop question chains properly.**
- **In the classic multihop group, the model mostly supplies the middle entity from memory:** 26 traces had no real chain, and only 3 got the middle entity from what they retrieved.

## 5. Known limitations

1. **The sanity tier is saturated.** The agent passes 97%, so further prompt changes need the citation tier or harder questions to show up.
2. **The verifier still has residual limits.**
   - Full-sentence gold answers (FRAMES) can't be matched by words.
   - The surname rule could, in principle, accept a different person with the same surname.

   Every answer records which test matched, so these can be audited.
3. **The classic multihop group (Bamboogle) is probably in the model's training data.** The baseline scores 9/10 and most agent traces don't chain.
4. **Every number comes from a single run.** Agent answers vary between runs, so differences of 1–2 questions per group are noise.
5. **The single judge is also the agent's model.** The gold reference limits self-preference, but no human agreement check has been done yet.
6. **The behaviour check is coarse.** The agent now often reads a page by a guessed title, which is valid multi-hop behaviour but uses fewer calls.
7. **Reproducibility gap.** The v2 and v3 runs used uncommitted code, so `config.json` records commit `4c603ea`, which isn't the code that ran. The saved prompt text is exact.
8. **41 of the 71 questions are hand-written by Claude and not yet reviewed by a human.**

## 6. Planned next steps

1. ~~Verifier matching~~ and ~~the no-chat prompt~~: done in v4.
2. **Full v4 run** on all 71 val questions, then repeat runs.
3. **Questions:**
   - Replace Bamboogle with chains whose middle step is recent or obscure.
   - Add harder refusal cases: plausible false premises, and Wikipedia having related but insufficient information.
   - Add over-cautious refusal checks.
4. **Statistics:** 2–3 repeat runs per configuration, comparing versions question by question.
5. **Judge check:** a human labels about 20 questions and we report agreement with the judge.
6. **Test split:** add a hand-written test set covering the new groups, re-check its 6 flagged FreshQA answers, and run it once at the end.

## 7. Reproduce

```bash
uv run python evals/build_dataset.py                                   # val split (71 items)
uv run python src/evaluation.py --label v3                             # agent + Opus judge
uv run python src/evaluation.py --label base --no-tools --prompt prompts_baseline_cited.jinja
uv run python src/evaluation.py --regrade runs/<dir>                   # re-score saved traces (calls judges)
uv run python src/evaluation.py --recheck runs/<dir>                   # recompute deterministic metrics only (free)
```

| Run | Directory |
|---|---|
| v1 | `runs/20261216-163716_v1` |
| baseline (58) | `runs/20261216-163921_baseline-notools` |
| v2 | `runs/20261216-165845_v2` |
| baseline (71) | `runs/20261216-170039_baseline-notools-v2set` |
| v3 | `runs/20261216-170529_v3-cited` |
| baseline, cited prompt | `runs/20261216-170735_baseline-cited` |

Each directory holds `summary.md`, which lists every failure with the judge's reasoning.
