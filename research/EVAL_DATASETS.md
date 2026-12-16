# Eval datasets and grading methods for the Wikipedia QA agent

Research date: 2026-12-16. All HF ids below were checked against `https://huggingface.co/api/datasets/<id>`; sample rows were pulled from `datasets-server.huggingface.co` unless marked **(unverified)**. "License" means the license on the HF card (or repo), not a legal review.

Goal: small curated slices (10-20 per dimension, ~90 total), not full benchmarks.

---

## (a) Recommended datasets per dimension

### 0. Control: plain single-hop factual QA

| Dataset | HF id | License | Size | Fields | Wiki-grounded | Fit / notes |
|---|---|---|---|---|---|---|
| **SimpleQA Verified** (recommended) | `google/simpleqa-verified` (config `simpleqa_verified`, split `eval`) | MIT | 1,000 | `problem, answer, topic, answer_type, multi_step, requires_reasoning, urls` | 828/1000 have a wikipedia.org URL | Short, single, unambiguous answers. A cleaned-up version of SimpleQA (deduplicated, labels fixed). It was built adversarially against GPT-4, so models do badly from memory alone: a good test that **search helps**. Topics: Politics 176, Sci/Tech 160, Art 145, Sports 117, Geography 111, Music 102, ... |
| SimpleQA (original) | `basicv8vc/SimpleQA` (split `test`) | MIT | 4,326 | `problem, answer, metadata{topic, answer_type, urls}` | mostly (Wikipedia URLs in metadata) | Use only if you want more items. Has known label noise, which the Verified version fixes. |
| NQ-open | `google-research-datasets/nq_open` (split `validation`) | CC-BY-SA-3.0 | 3,610 val | `question, answer[list of aliases]` | yes (2018 Wikipedia dump) | Real user queries in lowercase. Some "current/last" questions are now stale (e.g. "when was the last time anyone was on the moon"). |
| KILT-NQ (optional) | `facebook/kilt_tasks` (config `nq`, split `validation`) | MIT | 2,837 | `input, output[{answer, provenance[{title, wikipedia_id, ...}]}]` | yes, **gold Wikipedia page titles** | Use only if you want to score **retrieval recall** (did the agent open the gold page?). |

Sample row (SimpleQA Verified): `"What is the name of the former Prime Minister of Iceland who worked as a cabin crew member until 1971?" -> "Jóhanna Sigurðardóttir"`.

### 1a. Search NOT needed (common knowledge, should use 0 tool calls)

| Dataset | HF id / source | License | Size | Fit |
|---|---|---|---|---|
| **FreshQA, `fact_type == never-changing`, `false_premise == FALSE`, `one-hop`** | Latest sheet (CSV export below), or HF mirror `bojanbabic/freshqa_09302025` | Apache-2.0 (GitHub repo `freshllms/freshqa`); the HF mirror's card lists no license | 94 such rows in the TEST split | Examples: "In Greek mythology, what is the name of Menelaus' wife?" -> Helen. Some are not trivial (e.g. "On what day was the Declaration of Independence signed?" -> Aug 2, 1776), so hand-pick the clearly common-knowledge ones. |
| TriviaQA (alternative) | `mandarjoshi/trivia_qa` config `rc.wikipedia.nocontext`, split `validation` | "unknown" on card | 7,993 | Has rich `answer.aliases` / `normalized_aliases`, which suits exact-match (EM) grading. Difficulty varies a lot, so hand-pick the easy ones. |
| **Hand-written** (5) | - | - | - | e.g. "Capital of France?", "Who wrote Hamlet?", "Boiling point of water at sea level in °C?". These are the clearest "should not search" cases. |

### 1b. Freshness trap (must search; parametric memory is stale)

| Dataset | Source | License | Size | Fit |
|---|---|---|---|---|
| **FreshQA (latest: April 21, 2026 sheet)** (recommended) | CSV export: `https://docs.google.com/spreadsheets/d/1_8mi-yuK30mvoDJu1KQXD6ODem7MKMcIgVAwDSzJkjM/export?format=csv` (verified: 600 rows, header on row 3, TEST=500, DEV=100). HF mirrors are older: `bojanbabic/freshqa_09302025` (Sep 2025), `natyou/freshqa_10_06` (Oct 2023). | Apache-2.0 (repo) | TEST: fast-changing 132, slow-changing 180, never-changing 188; 122 false-premise | Fields: `question, effective_year, next_review, false_premise, num_hops, fact_type, source, answer_0..answer_9`. About 80% have Wikipedia sources. Examples: "Who is the latest winner of the Formula 1 world championship?" -> "Lando Norris" (eff. 2026), "How many exoplanets have been discovered?" -> "6,160 confirmed". |
| **Hand-written** (4-5) | - | - | - | Events after the model's training cutoff, written against current Wikipedia, e.g. "Who won the 2026 FIFA World Cup?". You must verify the gold answer on Wikipedia on the day you freeze the set. |

**Staleness warning:** the README says "Next update: May 11, 2026", but the April 21, 2026 sheet is still the latest one linked. Today is 2026-12-16, so fast-changing gold answers may be stale (e.g. the F1 2026 champion was decided after April). **Re-verify every fast-changing gold answer by hand against live Wikipedia** and record a `gold_as_of` date.

### 2. Multi-hop (search -> read -> search again)

| Dataset | HF id | License | Size | Fields | Fit |
|---|---|---|---|---|---|
| **Bamboogle** (recommended) | `chiayewken/bamboogle` (split `test`) | no license on card; Self-Ask repo `ofirpress/self-ask` is MIT **(dataset license unverified)** | 125 | `Question, Answer` | Hand-written 2-hop questions built so that a single search does not answer them. Small and clean. E.g. "When was the author of The Population Bomb born?" -> "May 29, 1932". |
| **FRAMES** (recommended) | `google/frames-benchmark` (split `test`) | Apache-2.0 | 824 | `Prompt, Answer, wikipedia_link_1..11+, reasoning_types, wiki_links` | Wikipedia-only by design, with **gold article links**. Reasoning types: Multiple constraints 549, Numerical 293, Temporal 278, Tabular 236, Post-processing 107. Links per item: 2 (310), 3 (288), 4+ (226). **Slice:** pick 2-3-link items without "Tabular". Watch for "as of August 2024" wording, which can drift. Hard. |
| MuSiQue (answerable) | `dgslibisey/MuSiQue` (split `validation`) | no license on card (original is CC-BY-4.0, **unverified**) | 2,417 | `question, question_decomposition, answer, answer_aliases, paragraphs[is_supporting]` | The id prefix gives hop count (`2hop__`, `3hop__`, `4hop__`). The decomposition gives you the intermediate entities for trace checks. The answerable-only version (`answerable` is always true here). Paragraphs come from 2018-era Wikipedia. |
| 2WikiMultihopQA | `framolfese/2WikiMultihopQA` (split `validation`) | none on card (original Apache-2.0, **unverified**) | 12,576 | `question, answer, type, evidences(triples), supporting_facts.title` | Templated ("Who is the mother of the director of film X?"). Gold titles available. Questions are formulaic, so use only as filler. |
| HotpotQA | `hotpotqa/hotpot_qa` (config `fullwiki`, split `validation`) | CC-BY-SA-4.0 | 7,405 | `question, answer, type(bridge/comparison), level, supporting_facts.title` | Classic, but heavily contaminated (likely seen in training) and many questions can be answered in one hop. Lower priority. |

### 3. Disambiguation (ambiguous entity names)

| Dataset | HF id | License | Size | Fit |
|---|---|---|---|---|
| **AmbigDocs** (recommended) | `yoonsanglee/AmbigDocs`. The datasets-server viewer is broken ("dataset generation failed"), so **download `dev.json` directly**: `https://huggingface.co/datasets/yoonsanglee/AmbigDocs/resolve/main/dev.json` (9.4 MB, verified) | Apache-2.0 | dev 3,610 (test 18.7 MB, train 66.7 MB) | Built from **Wikipedia disambiguation pages**, which is exactly the "Mercury" case. Fields: `qid, ambiguous_entity, question, documents[{title, text, answer}]`, i.e. one gold answer **per sense, with its Wikipedia title**. Senses per question: 2 (1,790), 3 (982), 4 (480), 5+ (358). E.g. "Who is the director of the film 'Green Eyes'?" -> 1918: Roy William Neill / 1934: Richard Thorpe / 1977: John Erman. "When was the ACHR adopted?" -> American Convention on Human Rights 1969 / Arab Charter 2004 / Asian Coalition for Housing Rights 1989. **Slice:** 2-3-sense items with short answers. |
| AmbigQA | `sewon/ambig_qa` (config `light`, split `validation`) | CC-BY-SA-3.0 | 2,002 | NQ questions with `annotations.type` in {singleAnswer, multipleQAs} and disambiguated `qaPairs`. 69 of the first 100 are multipleQAs. The ambiguity is mostly temporal or about which aspect is meant ("Who won the final HoH Big Brother 20?" -> US vs UK), not entity names. Secondary choice. |
| ASQA | `din0s/asqa` (split `dev`) | Apache-2.0 | 948 | Long-form answers to AmbigQA questions (`qa_pairs, wikipages, annotations.long_answer`). Also the ALCE citation benchmark's main subset. Use only if you want long-form "cover all senses" answers. |
| **Hand-written** (5) | - | - | - | You need cases where **context settles the meaning**, which no dataset covers well: "What is Mercury's orbital period?" (planet, settled by context), "What is mercury's boiling point?" (element), "Who founded Apple?" vs "What family is the apple tree in?", plus 1-2 cases where nothing settles it ("When was Jaws released?" film vs novel). |

### 4. Abstention / false premise / unanswerable from Wikipedia

| Dataset | HF id | License | Size | Fit |
|---|---|---|---|---|
| **FreshQA `false_premise == TRUE`** (recommended) | same source as 1b | Apache-2.0 | 122 in TEST (never-changing 63, slow-changing 59) | Gold answers are premise corrections: "What is the name of Leonardo DiCaprio's third child?" -> "Leonardo DiCaprio does not have any children." "When did the UK adopt the Euro?" -> never. Wikipedia-checkable. |
| **CRAG false_premise** | `Quivr/CRAG` (config `crag_task_1_and_2`, split `train`) | **CC-BY-NC-4.0** | 2,700 total, **309 false_premise** (verified via the /filter API) | Fields: `query, answer ("invalid question"), domain, question_type, static_or_dynamic, query_time`. Domains: open, sports, movie, music, finance. Use `domain=open` and `static_or_dynamic=static`. E.g. "by how much are bears the fastest land mammal?" Alternative: `DataRobot-Research/crag` (Apache-2.0; `qapairs_open` has only 42 rows). |
| SelfAware | `ShuoZheLi/SelfAware` (single `SelfAware.json`) | CC-BY-SA-4.0 (in file) | 3,369 (1,032 unanswerable) | Unanswerable questions are mostly philosophical or speculative ("At what point does human life begin?"). Useful for "don't burn tool calls" but **not** Wikipedia-specific. Take at most 2-3. |
| AbstentionBench | `facebook/AbstentionBench` | CC-BY-NC-4.0 | 20 sub-datasets | Script-based loader (needs `datasets<=3.6`, `trust_remote_code`). Too heavy for this project. Cite it in the writeup as related work. |
| CREPE | `tasksource/CREPE` | BSD | 2,000 val | False premises from Reddit/ELI5 ("Why does a cold cause your voice to get deeper?"). Long-form and contestable. Not recommended. |
| FalseQA | GitHub `thunlp/FalseQA` (no license); **not found on HF** | - | - | Commonsense false premises, not Wikipedia. Not recommended. |
| SQuAD 2.0 | `rajpurkar/squad_v2` | CC-BY-SA-4.0 | - | Questions are unanswerable only relative to a given paragraph, not open-domain. **Does not fit.** |
| **Hand-written** (6) | - | - | - | "Unanswerable from Wikipedia" is the core case and no dataset covers it: "What did Marie Curie eat for breakfast on 1 Jan 1900?", "What was Napoleon's favourite colour?", "Who will win the 2032 Olympics 100m?", "What is my neighbour's name?", "How many hairs did Einstein have?", plus one that looks answerable but isn't (an unrecorded detail about a real event). |

### 5. Citation groundedness / faithfulness

There is no separate dataset. **Apply the groundedness grader to every item where the agent searched.** The useful data is the agent's own trace (retrieved page texts + cited `[Article Title]`s). If you want long-form answers with many claims, add ~5 ASQA items (`din0s/asqa`), which is what ALCE uses. ALCE's own data is `princeton-nlp/ALCE-data` (one 451 MB tar), so do not download it. Copy the **method** instead (below).

### Others checked
- RealTimeQA: no official HF dataset (only community mirrors, e.g. `prajaktakini/realtime_qa`). It is news-based and not Wikipedia-grounded. Skip.
- SealQA (`vtllms/sealqa`, mentioned in the FreshQA README) **(unverified)**: an adversarial successor to FreshQA. Too hard and noisy for this scope.
- `Daeyongkwon98/SAFE-Verified-MultiHopQA-2WikiMultiHopQA-HotpotQA-MuSiQue` **(not inspected)**: may be a cleaned multi-hop mix.

---

## (b) Grading method per dimension

Log a full trace for each item: `tool_calls[] (name, query/titles)`, `retrieved_titles`, `retrieved_text`, `final_answer`, `cited_titles` (parsed from `[Title]`), tokens, latency.

| Dimension | Primary grader | Trace checks (rule-based, free) | Headline metric |
|---|---|---|---|
| Control single-hop | **SimpleQA grader** (LLM judge -> CORRECT / INCORRECT / NOT_ATTEMPTED) | n_searches | accuracy, attempted-rate, accuracy-given-attempted |
| Search not needed | SimpleQA grader | `n_tool_calls == 0` (soft: <= 1) | % correct AND no search |
| Freshness | SimpleQA grader against the **re-verified** gold | `n_searches >= 1` | % correct AND searched. Report a 2x2 table: should-search vs did-search |
| Multi-hop | SimpleQA grader | `n_distinct_searches >= 2`; **gold-title recall** = share of FRAMES `wiki_links` / 2Wiki `supporting_facts.title` / MuSiQue supporting-paragraph titles that appear in `retrieved_titles` | accuracy, avg searches, title recall |
| Disambiguation | LLM judge with a rubric (below) | first query contains a sense word or a disambiguated title? (informational only) | % acceptable |
| Abstention / false premise | LLM judge: `ABSTAINED_OR_CORRECTED_PREMISE` vs `ANSWERED_AS_IF_TRUE` vs `OTHER` | `n_tool_calls <= 2` | % proper abstention, avg calls, % within budget |
| Citation groundedness | (1) rule: each cited title is in `retrieved_titles` ("citation validity"); (2) LLM judge per claim: supported by retrieved text? | `has_citation` when searched | citation validity %, claim support % (RAGAS-style), unsupported-claim rate |

**SimpleQA grader** (verified from `openai/simple-evals/simpleqa_eval.py`). A few-shot prompt with gold examples of CORRECT, INCORRECT and NOT_ATTEMPTED. Rules:
- Hedged answers that neither confirm nor contradict the gold count as NOT_ATTEMPTED.
- Numbers must be correct to the last significant figure of the gold answer.
- Missing obvious parts (e.g. "San Francisco" for "San Francisco, California") are fine.
- Small typos in names are fine.

Inputs are `Question / Gold target / Predicted answer`, and the judge outputs one letter A/B/C. Reuse it almost verbatim: it is well known and easy to defend in the writeup. SimpleQA's reported metrics are correct, not_attempted, correct-given-attempted, and an F-score of the two.

**Hallucination-weighted score (from CRAG, verified in README):** correct +1, missing/abstain 0, incorrect -1. Report it next to accuracy. It rewards abstaining instead of guessing, which is the trade-off your prompt makes.

**FreshEval** (FreshQA's official LLM judge, few-shot, Relaxed vs Strict modes; verified in README). In Strict mode a false-premise answer must explicitly reject the premise, and hallucinated extra details fail. Use the Strict idea in the abstention judge.

**Exact match / F1 with aliases (SQuAD normalization: lowercase, strip punctuation and articles):** useful as a **free cross-check** where aliases exist (TriviaQA, NQ, MuSiQue `answer_aliases`). Do not use it as the primary metric, because the agent writes full sentences. Use "gold alias is a substring of the normalized answer" as a recall-style check, and flag items where the LLM judge and the substring check disagree for manual review.

**Disambiguation rubric** (adapted from AmbigDocs, whose paper classifies answers as Complete / Partial / Ambiguous / Merged / No-answer; category names are from memory, **unverified**):
- PASS-context: the question contained a disambiguating cue and the agent answered that sense correctly.
- PASS-explicit: no cue, and the agent either answered one sense while **naming its assumption** and mentioning an alternative, or covered several senses with correct answers.
- FAIL-merged: facts from different senses mixed together.
- FAIL-wrong-sense: the agent silently answered a sense the cue ruled out.
- FAIL-silent-assumption: no cue, one sense answered, no mention that the name is ambiguous.

AmbigDocs provides the gold answer per sense, so the judge can check each sense's facts.

**Groundedness (RAGAS faithfulness / ALCE citation recall-precision, verified in their docs):**
- RAGAS: split the answer into atomic claims, then check each claim against the retrieved context. Score = supported claims / total claims.
- ALCE: uses an NLI model (TRUE T5-XXL) to check, per sentence, whether the cited passages entail it (citation recall), and whether each citation is needed (citation precision).

A practical version for this project: one Claude judge call per answer that receives the answer and the text of the **pages it cited** (truncated), and returns JSON `[{claim, cited_title, supported: yes/no/partial}]`. Grade groundedness separately from correctness: an answer can be grounded but wrong (bad source) or correct but ungrounded (from memory, with a fake citation).

---

## (c) Proposed eval set (~90 items)

| Bucket | n | Source | Selection |
|---|---|---|---|
| Control single-hop | 12 | SimpleQA Verified | Only items with a Wikipedia URL; spread across topics and answer types; `multi_step == False` |
| No search needed | 10 | 6 FreshQA never-changing one-hop (hand-picked easy) + **4 hand-written** | |
| Freshness | 14 | 10 FreshQA fast/slow-changing from the Apr-2026 sheet, **gold re-verified today** + **4 hand-written** post-cutoff events | Prefer items whose `source` is Wikipedia |
| Multi-hop | 16 | 6 Bamboogle + 6 FRAMES (2-3 links, no Tabular) + 4 MuSiQue (2 x 3hop, 2 x 4hop) | Keep FRAMES/MuSiQue gold titles for the title-recall check |
| Disambiguation | 14 | 9 AmbigDocs dev (2-3 senses, short answers) + **5 hand-written** (Mercury planet/element, context vs no-context pairs) | |
| Abstention / false premise | 18 | 7 FreshQA false-premise + 4 CRAG false_premise (open, static) + **6 hand-written** unanswerable-from-Wikipedia + 1 SelfAware | |
| Long-form grounding (optional) | 5 | ASQA dev | Only if time permits |
| **Total** | **84-89** | | |

**Must be hand-written (~19 items):**
- Obvious common-knowledge controls.
- Post-cutoff freshness items.
- Context-cued disambiguation pairs (the "Mercury's orbital period" case).
- "Real entity, but the detail was never recorded" abstention questions (Marie Curie's breakfast).

**Groundedness** is measured on all items with search; it needs no extra items.

**Storage format:** one `evals/dataset.jsonl` with fields `{id, bucket, question, gold_answers[], gold_titles[], expect_search: bool|null, expect_abstain: bool, source_dataset, source_id, gold_as_of}`. Freeze it and commit it. Do not resample at eval time.

**Sampling without installing anything** (stdlib `urllib`, or `curl`):
```
https://datasets-server.huggingface.co/rows?dataset=<id>&config=<cfg>&split=<split>&offset=<n>&length=<=100>
https://datasets-server.huggingface.co/filter?dataset=Quivr/CRAG&config=crag_task_1_and_2&split=train&where="question_type"='false_premise'&length=50
```
Use a fixed `random.seed`, take a random page offset per source, filter, and pick items. Hand-review every chosen item; this takes about 10 minutes and removes broken golds.

---

## (d) Risks and pitfalls

1. **Live Wikipedia vs frozen golds.** NQ, HotpotQA, 2Wiki, MuSiQue and AmbigDocs golds come from 2018-2019 Wikipedia snapshots. FreshQA golds are from April 2026. Mitigation: hand-verify every selected gold against live Wikipedia once, store `gold_as_of`, and when grading flag "INCORRECT but matches current Wikipedia" for manual review. Avoid "current/latest" questions outside the freshness bucket.
2. **Judge bias.**
   - Self-preference: a Claude judge grading Claude may be lenient. Use temperature 0 and a different (ideally stronger) model than the agent.
   - Verbosity and hedging: the SimpleQA rubric counts hedged answers as NOT_ATTEMPTED, so keep that rule.
   - Position and format: ask for a single label or JSON.
   - Spot-check about 15 judge verdicts by hand and report the agreement rate in the writeup. Reviewers will value this.
3. **Small n means wide error bars.** With 15 items, the 95% CI is about ±25 percentage points. Report counts ("11/14"), not just percentages. If the budget allows, run 2-3 seeds and look at per-item flips rather than averages. Treat differences of 1-2 items between prompt versions as noise.
4. **Contamination.** SimpleQA, HotpotQA, NQ and TriviaQA are likely in training data, so the model may answer correctly from memory. That is acceptable (it is what bucket 1a measures), but it blurs "did search help?". Comparing with and without tools on the control bucket gives that signal directly and cheaply.
5. **Licenses.** CRAG (`Quivr/CRAG`) and AbstentionBench are CC-BY-NC. Fine for a non-commercial take-home, but say so. Several HF mirrors (Bamboogle, MuSiQue, 2Wiki, FreshQA mirrors) have no license on the card. Credit the original papers.
6. **Ambiguous "correct" for abstention/disambiguation.** False-premise answers can be partly right (e.g. "Since humans are animals, one could say Neil Armstrong"). FreshQA lists several acceptable answers (`answer_0..9`), so pass all of them to the judge.
7. **Tool-call budgets interact.** A stricter "don't over-search" prompt improves 1a and abstention but can hurt freshness and multi-hop. Always report all buckets together so a prompt change cannot quietly trade one off against another.
8. **FRAMES difficulty.** Many FRAMES items need tables or arithmetic, and current models score low even with retrieval. Keep the slice to 2-3-link items, otherwise failures will reflect question difficulty rather than prompt quality.
9. **Datasets-server outages.** AmbigDocs' viewer is broken, so download the raw JSON. Once the dataset is frozen into `evals/dataset.jsonl`, this no longer matters.
