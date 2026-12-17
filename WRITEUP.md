# Wikipedia QA Agent: Design Doc

- **Model:** Claude Opus 5.5 (`claude-opus-5-5`, `medium` effort) for the agent. Claude Opus 5.5 for the judge.
- **Time spent:** about 6.5 hours of wall-clock time on 16 Dec 2026 (14:40–21:10), including the eval runs, writeup and slides. Roughly 2–2.5 hours of that was active back-and-forth with Claude Code, going by the transcript timestamps.
- **Video (~5 min):** https://youtu.be/JyBc1F5Axts
- **Detailed numbers:** [evals/REPORT.md](evals/REPORT.md). **My starting notes:** [DESIGN.md](DESIGN.md), [EVAL_DIMENSIONS.md](EVAL_DIMENSIONS.md), [PIPELINE.md](PIPELINE.md), [BAD_RESPONSES.md](BAD_RESPONSES.md).

---

## 1. What I built

A CLI agent ([src/agent.py](src/agent.py)) that answers a question with Claude and live English Wikipedia. It prints a trace of every tool call and ends with "search used: yes / no". There is also an eval harness ([src/evaluation.py](src/evaluation.py)) that runs the agent on a pinned question set, grades it and writes a report per run.

- **Tools:**
  - `search_wikipedia(query)` returns the top 5 articles, each with its title, the matched snippet and the opening of its lead section.
  - `read_pages(titles, focus)` returns up to 3 rendered articles, with infobox fields and tables as text. A page over 20k characters comes back as its lead, a table of contents, and the sections that best match `focus`, ranked by a small BM25.
  - Both tools' schemas are generated from pydantic models, which also validate every call the model makes.
- **Data source: the live MediaWiki API, not a dump.** About a quarter of my questions (19 of 71) are about things after the model’s training cutoff, so freshness was the point. The live API also means there's no index to build or keep current. The cost is latency (median 5.9 s per question) and rate limits, which are handled with at most two requests in flight and retries with backoff on 429/503.

## 2. Prompt engineering approach

The prompt ([src/prompts.jinja](src/prompts.jinja)) is a short set of tagged rules. Each rule exists because of a specific failure mode, and each failure mode has an eval group that checks it.

| Prompt section | What it does | Why |
|---|---|---|
| `when_to_search` | Answer stable, well-known facts directly; search anything specific, recent or uncertain. "When in doubt, search." | Searching for the capital of France only adds cost and latency. But the model has a training cutoff, and a confident wrong answer is worse than one extra search. |
| `how_to_search` | Keyword queries rather than sentences; read lead excerpts first; pass `focus` to `read_pages`; resolve chains one link at a time; about 6 tool calls at most | The search is a keyword engine, so sentence-style queries return noise. On multi-hop questions the model is tempted to guess the middle entity instead of looking it up. |
| `ambiguity` | Use context to pick the sense; otherwise answer the likeliest sense and say so. Applies even when answering from memory. | Names like "Mercury" or "Apple" are well known and still ambiguous. v1 only flagged ambiguity when it searched. |
| `when_not_to_answer` | Say plainly that information isn't recorded, or correct a false premise; stop after one or two checks | Without this, the model either invents an answer or keeps searching for something Wikipedia will never have. |
| `answer_format` | Answer first; inline `[Title]` citations only to articles actually retrieved; a `Sources:` block of verbatim quotes | Verbatim quotes turn "is this grounded?" from a judgment call into a string match that a script can check. |
| `no_chat` | Greetings, small talk and gibberish get one fixed line, with no search | It started from a real bad response I logged: the agent replied to "salam aleykumov" with a friendly greeting. |

**What I deliberately left out:**

- **No few-shot examples.** On a saturated benchmark they would mostly teach the eval set's own phrasing.
- **No "always search" rule.** Deciding whether to search is part of what's being measured.
- **No automatic retrieval before the model answers.** The model decides whether to search.
- **No Wikidata.** Infoboxes and tables covered the structured facts I needed.

## 3. Eval design

**Dimensions.** I wrote these down before building anything ([EVAL_DIMENSIONS.md](EVAL_DIMENSIONS.md)):

- **Search needed or not.** An agent that always searches wastes money; one that never searches goes stale.
- **Multi-hop.** Search, read, then search again on what was found, rather than filling the middle step from memory.
- **Disambiguation.** Does it notice that a name is ambiguous, and handle it?
- **Abstention and nonsense.** It should refuse to invent answers, and should not chat.
- **Grounding and verifiable citations.** Is every claim backed by text that was actually retrieved?

**Dataset.** There are 71 val questions in 10 groups and 30 held-out test questions. They come from pinned public sets (SimpleQA Verified, FreshQA, Bamboogle, FRAMES, AmbigDocs), plus hand-written questions for the gaps:

- post-cutoff events;
- answers that exist only in an infobox or table;
- answers more than 20k characters into an article;
- greetings and gibberish.

Every item records its provenance. Dataset answers were re-checked against live Wikipedia, and each check is logged with a quote (`gold_review.jsonl`).

**Metrics:**

- **pass:** an LLM judge using a SimpleQA-style rubric. Separate rubrics grade ambiguity and abstention.
- **CRAG score:** (correct − incorrect) / n, so a refusal scores better than a wrong answer.
- **verified:** the answer is correct, and a quote appears verbatim in the live cited article and contains the gold answer. This check is deterministic.
- **evidence retrieved:** whether the gold answer appeared in any tool output. This separates retrieval misses from reasoning errors.
- **behaviour:** whether the agent searched, didn't search, or stayed under a call budget.
- **grounding**, plus **cost** and **latency**.

**Key choices and why:**

- **A no-tools baseline as a control.** It's the same model with a plain prompt, so every gain is measured against what the model already knows. The hardest groups keep a question only if the baseline fails it (13 of 14 candidates kept).
- **A deterministic quote verifier, not just the judge.** An LLM judge can't tell a real quote from a plausible one. The verifier fetches the cited article itself and ignores what the agent's tools returned.
- **A measured judge.** I started with an Opus, Sonnet and Haiku panel. It agreed on 114 of 116 verdicts and Opus was never outvoted, so I switched to a single Opus judge.
- **Re-grading without re-running.** `--regrade` and `--recheck` re-score saved traces, so a verifier fix doesn't require new agent runs.

## 4. Results: where it succeeds, where it fails

| Run | Pass (of 71) | CRAG | Quotes found verbatim | Correct + verified (of 43) |
|---|---|---|---|---|
| Baseline, no tools | 43 | +0.47 | 35% (cited prompt) | 4 |
| v3 | 69 | +0.96 | 99% | 39 |
| **v4 (current)** | **69** | **+0.96** | **99%** | **38** |
| Test split (held out) | not run yet | | | |

The v3 and v4 rows use the v4 quote matcher. The baseline's verbatim and verified figures come from a run with the same Sources instruction, quoting from memory.

**Succeeds**, comparing v4 to the baseline:

- Post-cutoff chains: 5/5 vs 0/5.
- Table and infobox lookups: 5/5 vs 0/5.
- Freshness: 9/9 vs 3/9.
- Ambiguity: 7/8 vs 4/8.
- Nonsense: 4/4 vs 2/4.
- No regressions on easy or unanswerable questions: no_search 8/8 (with 0 tool calls) and abstention 8/8.
- Citations became checkable: 99% of the agent's quotes are verbatim, against 35% for the baseline quoting from memory.
- Cost: about $0.04 per question for the agent.

**Fails, or weak:**

- **Confident memory.** In v4 the agent answered "What is the boiling point of mercury?" without searching. The °C value was right and the kelvin value wrong (673.88 instead of 629.88).
- **Multi-hop from memory.** On classic multi-hop questions (Bamboogle) the model usually supplies the middle entity itself: 26 traces never chained on retrieved text. The baseline scores 9/10 on that group, so it mostly measures memorisation.
- **Short quotes.** An infobox line like "Total: 305" is too short for the verifier to accept on its own, so a correct answer goes unverified.

**What I learned:**

- **The main risk is skipping search when memory feels sure,** not bad searching.
- **The sanity tier saturated quickly (97%).** After v2, the useful signal came from the citation tier and from per-question diffs between versions, not from the headline pass rate.
- **A single run moves by about ±2 questions out of 71.** Version-to-version differences of 1–2 questions are noise.

## 5. Key iterations

| Version | Change | Triggered by | Effect |
|---|---|---|---|
| v1 | Two tools; prompt rules for searching, ambiguity and abstention; inline citations | The brief and my eval dimensions | 55/58, against 42/58 without tools |
| v2 | `read_pages` reads the rendered page (infobox and tables); long pages return focus-matched sections (BM25) instead of the first 20k characters | My review: the 20k-character cut meant answers deeper in a page, or in tables, were invisible | 69/71; table lookups 5/5; grounding 0.84 → 0.91. Regression: started chatting back to "salam aleykumov" |
| v3 | `Sources:` block of verbatim quotes, plus the deterministic verifier | The judge couldn't tell real citations from plausible ones | Same 69/71; quotes now checkable (99% verbatim); +18% cost |
| v4 | `no_chat` rule; audited token and surname quote matching; Wikipedia request limiting and backoff | The v2 chat regression; verifier false negatives (date formats, ordinals, surnames) | Nonsense 4/4; 38/43 verified; still 69/71 |

## 6. Limitations and next steps

**Limitations:**

- **Self-judged.** The judge is the same model as the agent. The gold reference limits self-preference, but there's no human agreement check yet.
- **Single runs.** Every number comes from one run, and differences of 1–2 questions per group are noise.
- **Memorised data.** Bamboogle is probably in the training data, and the deep-page Panama Canal question has two valid record holders, so its gold answer needs review.
- **Unreviewed questions.** 41 of the 71 val questions were drafted by Claude and haven't been reviewed by a human yet.
- **Reproducibility gap.** v2 and v3 ran on uncommitted code, so their `config.json` records the wrong commit; the saved prompt text is exact. v4 ran from a clean, committed tree.

**With more time:**

1. **Run the held-out test split once,** after re-checking its 6 flagged FreshQA answers.
2. **Do 2–3 repeat runs per version** and compare them question by question.
3. **Have a human label about 20 verdicts** and report agreement with the judge.
4. **Build harder sets:** chains whose middle step is obscure or recent (to replace Bamboogle), plausible false premises, cases where Wikipedia has related but insufficient information, and over-refusal checks.
5. **Fix the verifier's short-quote rule** so it accepts infobox label–value lines.

## 7. How I used AI

I used Claude Code throughout: for the implementation, for a research sub-agent that surveyed open QA datasets, and for drafting reports. The transcripts are in [transcripts/](transcripts/), with API keys and email addresses redacted. The first ~20-minute session's transcript was lost locally.

Where I directed or overrode it:

- **I set the frame before any code.** I wrote the goals and time budget ([DESIGN.md](DESIGN.md)), the five eval dimensions ([EVAL_DIMENSIONS.md](EVAL_DIMENSIONS.md)) and the user-facing pipeline ([PIPELINE.md](PIPELINE.md)) myself.
- **Reviewing the agent caught real bugs.** I found the 20k-character truncation in `read_pages`, which became v2 and the `deep_page` group. I logged the "salam aleykumov" chat reply in [BAD_RESPONSES.md](BAD_RESPONSES.md), which became the `nonsense` group and the v4 fix.
- **Datasets were checked, not taken on trust.** Proposed sets were reviewed: MuSiQue was dropped for ungrammatical questions and CRAG for its size and non-commercial license. Stale gold answers were re-checked against live Wikipedia.
- **Judge choices were mine.** The panel was measured before being cut to one judge, and some models were ruled out as judges.
- **Claude's own output was checked.** For example, the generated pydantic schemas were checked to be byte-identical to the hand-written ones before switching, and the transcripts were scanned for secrets before publishing.
