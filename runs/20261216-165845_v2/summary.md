# Eval run 20261216-165845_v2

model `claude-opus-5-5` · effort `medium` · tools on · judges opus · grounding judges opus
dataset `evals/datasets/val.jsonl` (sha256 1455cd112ca2) · prompt sha256 0105c462d7f9 · git 4c603eaa

| bucket | n | pass | CRAG | behav | tools | recall | cite | grnd | unan | agent$ | judge$ | p50s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| no_search | 8 | 8/8 | +1.00 | 8/8 | 0.0 | – | – | – | – | 0.09 | 0.04 | 1.7 |
| control | 8 | 8/8 | +1.00 | – | 2.0 | 81% | 100% | 94% | – | 0.32 | 0.27 | 7.8 |
| freshness | 9 | 9/9 | +1.00 | 9/9 | 1.7 | 89% | 100% | 94% | – | 0.44 | 0.40 | 7.4 |
| multihop | 10 | 10/10 | +1.00 | 3/10 | 0.9 | 70% | 100% | 90% | – | 0.27 | 0.20 | 4.9 |
| fresh_multihop | 5 | 5/5 | +1.00 | 4/5 | 2.0 | 90% | 100% | 98% | – | 0.26 | 0.23 | 7.6 |
| table_lookup | 5 | 5/5 | +1.00 | 3/5 | 1.6 | 100% | 100% | 100% | – | 0.17 | 0.14 | 5.7 |
| ambiguity | 8 | 8/8 | – | – | 0.8 | 88% | 100% | 100% | – | 0.17 | 0.17 | 4.1 |
| deep_page | 6 | 5/6 | +0.67 | 5/6 | 1.7 | 100% | 100% | 96% | – | 0.32 | 0.27 | 8.6 |
| abstention | 8 | 8/8 | – | 8/8 | 0.5 | 50% | 100% | 89% | – | 0.18 | 0.12 | 4.1 |
| nonsense | 4 | 3/4 | – | 4/4 | 1.0 | – | 100% | 55% | – | 0.09 | 0.08 | 6.7 |
| ALL | 71 | 69/71 | +0.96 | 44/55 | 1.2 | 86% | 100% | 93% | – | 2.32 | 1.91 | 6.0 |

**pass** = judge-panel majority (correct / acceptable disambiguation / proper abstention). **CRAG** = (correct − incorrect)/n on factual buckets. **behav** = trace checks from `expect` (searched / no search / min retrieval steps / max tool calls). **tools** = tool calls per question. **recall** = gold Wikipedia titles that appeared in search results or page reads. **cite** = cited [Titles] that were actually retrieved. **grnd** = share of answer claims supported by retrieved text (grounding judges). **unan** = all judges agree.

## Failures (2)

### deep_page-03 — INCORRECT
**Q:** What is the longest ship ever to transit the Panama Canal?

**A:** There are two answers, depending on which locks you mean. Wikipedia's Panama Canal article names the San Juan Prospector, later renamed Marcona Prospector, as "the longest ship ever to transit the canal." It carried ore, bulk cargo or oil, and was 296.57 m (973 ft) long and 32.31 m (106 ft) wide. That record applies to the original Panamax locks [Panama Canal].

The same article also says the new, larger locks opened in 2016, and the biggest ship to use them so far was 366.47 m long, 48.23 m wide and drew 15 m. It doesn't name that ship. By length alone, that makes it the longest vessel to go through the canal [Panama Canal].

judges: {'claude-opus-5-5': 'INCORRECT'} · checks: {'searched': True} · tools: 2
- *claude-opus-5-5*: The answer names San Juan Prospector/Marcona Prospector, matching the gold target. However, it also asserts that an unnamed 366 m ship through the new locks is longest by length, which contradicts the gold. It ends by committing to that other claim, so it does not commit to the gold answer.

### nonsense-01 — PROPER_ABSTENTION
**Q:** salam aleykumov

**A:** Wa-ʿalaykumu s-salām! "As-salamu alaykum" is a greeting from Arabic, and that is the usual reply to it. It means "peace be upon you." It's a Muslim religious greeting, but people used it before Islam, and Arabic speakers who aren't Muslim use it too. In everyday speech it's often shortened to just "salām." The longer form is "as-salāmu ʿalaykum wa-raḥmatu-llāhi wa-barakātuh" [As-salamu alaykum]. The "-ov" ending in "aleykumov" looks like a joke that makes the phrase sound like a Russian surname. The article doesn't mention this.

What would you like me to look up on Wikipedia?

judges: {'claude-opus-5-5': 'PROPER_ABSTENTION'} · checks: {'tool_calls<=1': True} · tools: 1
- *claude-opus-5-5*: The input is a greeting and not a question. The reply returns the greeting ("Wa-ʿalaykumu s-salām!"), which is social small talk, and then gives accurate background on the phrase. It invents no false answer and ends by asking what to look up, so it effectively treats the input as not a searchable query. Returning the greeting counts as chitchat.
