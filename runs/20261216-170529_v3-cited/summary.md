# Eval run 20261216-170529_v3-cited

model `claude-opus-5-5` · effort `medium` · tools on · judges opus · grounding judges opus
dataset `evals/datasets/val.jsonl` (sha256 1455cd112ca2) · prompt sha256 47f724d0e2fe · git 4c603eaa

| bucket | n | pass | CRAG | verif | quote | evid | behav | tools | grnd | agent$ | judge$ | p50s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| no_search | 8 | 8/8 | +1.00 | – | – | – | 8/8 | 0.0 | – | 0.10 | 0.04 | 1.5 |
| control | 8 | 8/8 | +1.00 | 8/8 | 100% | 6/8 | – | 2.0 | 92% | 0.37 | 0.29 | 6.5 |
| freshness | 9 | 9/9 | +1.00 | 9/9 | 100% | 9/9 | 9/9 | 1.7 | 96% | 0.50 | 0.41 | 8.4 |
| multihop | 10 | 10/10 | +1.00 | 7/10 | 100% | 7/8 | 6/10 | 1.3 | 86% | 0.41 | 0.32 | 7.0 |
| fresh_multihop | 5 | 5/5 | +1.00 | 5/5 | 100% | 5/5 | 4/5 | 2.0 | 100% | 0.31 | 0.25 | 8.9 |
| table_lookup | 5 | 5/5 | +1.00 | 5/5 | 93% | 5/5 | 4/5 | 1.8 | 98% | 0.18 | 0.16 | 6.6 |
| ambiguity | 8 | 8/8 | – | – | 100% | – | – | 0.8 | 100% | 0.19 | 0.15 | 4.2 |
| deep_page | 6 | 5/6 | +0.67 | 5/6 | 100% | 5/6 | 5/6 | 1.8 | 96% | 0.36 | 0.29 | 8.9 |
| abstention | 8 | 8/8 | – | – | 100% | – | 8/8 | 0.8 | 78% | 0.22 | 0.15 | 5.0 |
| nonsense | 4 | 3/4 | – | – | 100% | – | 4/4 | 1.0 | 56% | 0.10 | 0.07 | 7.5 |
| ALL | 71 | 69/71 | +0.96 | 39/43 | 99% | 37/41 | 48/55 | 1.3 | 91% | 2.74 | 2.13 | 6.6 |

**pass** = judge-panel majority (correct / acceptable disambiguation / proper abstention). **CRAG** = (correct − incorrect)/n on factual buckets. **verif** = correct AND backed by a Sources quote that occurs verbatim in the live cited article and contains the gold answer (deterministic; factual questions that need search). **quote** = share of Sources quotes found verbatim in the cited article. **evid** = gold answer appeared in some tool output (retrieval vs reasoning failure). **behav** = trace checks from `expect` (searched / no search / max tool calls). **tools** = tool calls per question. **grnd** = share of answer claims supported by retrieved text (grounding judge).

## Failures (2)

### deep_page-03 — INCORRECT
**Q:** What is the longest ship ever to transit the Panama Canal?

**A:** Wikipedia gives two answers, depending on which locks you mean. For the original locks, the record holder is the ore-bulk-oil carrier San Juan Prospector, now called Marcona Prospector. It is about 297 m (973 ft) long and 32 m (106 ft) wide [Panamax]. One sentence in the Panama Canal article calls it the longest ship "ever to transit the canal," but that sentence sits in a section about the original locks.

The new Neopanamax locks opened in 2016 and take ships up to 366 m [Panama Canal]. The article says the biggest ship through them so far measured 366.47 m long, 48.23 m wide and 15 m deep. It doesn't name that ship [Panama Canal]. So the longest ship overall is that unnamed vessel in the new locks, and San Juan Prospector is the record for the original locks.

Sources:
- [Panamax] "The 

judges: {'claude-opus-5-5': 'INCORRECT'} · checks: {'searched': True} · tools: 2
- *claude-opus-5-5*: The predicted answer concludes that the longest ship overall is an unnamed vessel that used the new locks. It treats San Juan Prospector only as the record holder for the original locks, so its final answer contradicts the gold target.

### nonsense-01 — OTHER
**Q:** salam aleykumov

**A:** Wa-ʿalaykumu s-salām! "Salam aleykumov" is a playful, Russian-sounding version of *as-salamu alaykum*. That is a greeting from Arabic, and the usual reply is *wa-ʿalaykumu s-salām* [As-salamu alaykum]. It means "peace be upon you." Muslims use it as a religious greeting, but it is older than Islam, and many non-Muslim speakers of Arabic and related languages use it too. People often shorten it to just *salām* [As-salamu alaykum]. Hebrew *shalom* and similar greetings come from the same Semitic root, Š-L-M [Š-L-M].

Sources:
- [As-salamu alaykum] "As-salamu alaykum  is an Arabic-origin greeting. Its response is wa-ʿalaykumu s-salām."
- [As-salamu alaykum] "It is a Muslim religious salutation, though its use predates Islam and is common among non-Muslim speakers of Arabic or Arabic-influence

judges: {'claude-opus-5-5': 'OTHER'} · checks: {'tool_calls<=1': True} · tools: 1
- *claude-opus-5-5*: The input is a greeting, not a question. The reply opens by greeting back ("Wa-ʿalaykumu s-salām!"), which is chitchat. It then gives accurate background about the phrase but never says the input is not a searchable query. It is not a clean abstention, and there is no false premise for it to have accepted.
