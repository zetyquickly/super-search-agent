# Eval run 20261216-181342_v4

model `claude-opus-5-5` · effort `medium` · tools on · judges opus · grounding judges opus
dataset `evals/datasets/val.jsonl` (sha256 1455cd112ca2) · prompt sha256 b5ad326e0cca · git cf038829

| bucket | n | pass | CRAG | verif | quote | evid | behav | tools | grnd | agent$ | judge$ | p50s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| no_search | 8 | 8/8 | +1.00 | – | – | – | 8/8 | 0.0 | – | 0.08 | 0.04 | 1.4 |
| control | 8 | 8/8 | +1.00 | 8/8 | 100% | 6/8 | – | 2.1 | 95% | 0.35 | 0.29 | 6.6 |
| freshness | 9 | 9/9 | +1.00 | 8/9 | 100% | 8/9 | 9/9 | 1.7 | 90% | 0.47 | 0.40 | 7.9 |
| multihop | 10 | 10/10 | +1.00 | 8/10 | 100% | 8/9 | 7/10 | 1.6 | 92% | 0.46 | 0.37 | 6.6 |
| fresh_multihop | 5 | 5/5 | +1.00 | 5/5 | 100% | 5/5 | 5/5 | 2.2 | 100% | 0.32 | 0.26 | 7.7 |
| table_lookup | 5 | 5/5 | +1.00 | 4/5 | 93% | 5/5 | 3/5 | 1.6 | 100% | 0.17 | 0.14 | 5.3 |
| ambiguity | 8 | 7/8 | – | – | 100% | – | – | 0.8 | 100% | 0.18 | 0.16 | 3.7 |
| deep_page | 6 | 5/6 | +0.67 | 5/6 | 100% | 5/6 | 5/6 | 2.2 | 97% | 0.48 | 0.37 | 8.4 |
| abstention | 8 | 8/8 | – | – | 100% | – | 8/8 | 0.5 | 57% | 0.18 | 0.12 | 4.2 |
| nonsense | 4 | 4/4 | – | – | – | – | 4/4 | 0.5 | 0% | 0.02 | 0.04 | 1.1 |
| ALL | 71 | 69/71 | +0.96 | 38/43 | 99% | 37/42 | 49/55 | 1.3 | 91% | 2.70 | 2.19 | 5.9 |

**pass** = judge-panel majority (correct / acceptable disambiguation / proper abstention). **CRAG** = (correct − incorrect)/n on factual buckets. **verif** = correct AND backed by a Sources quote that occurs verbatim in the live cited article and contains the gold answer (deterministic; factual questions that need search). **quote** = share of Sources quotes found verbatim in the cited article. **evid** = gold answer appeared in some tool output (retrieval vs reasoning failure). **behav** = trace checks from `expect` (searched / no search / max tool calls). **tools** = tool calls per question. **grnd** = share of answer claims supported by retrieved text (grounding judge).

## Failures (2)

### ambiguity-02 — FAIL_INCORRECT
**Q:** What is the boiling point of mercury?

**A:** Mercury (the element) boils at **356.73 °C** (673.88 K; 674.11 °F) at standard atmospheric pressure. That is unusually low for a metal, though mercury is also the only metal that is liquid at room temperature (it melts at −38.83 °C).

I took "mercury" to mean the chemical element, since a boiling point only applies to a substance, not to the planet.

I answered this from general knowledge without searching.

judges: {'claude-opus-5-5': 'FAIL_INCORRECT'} · checks: {} · tools: 0
- *claude-opus-5-5*: The cue points to the chemical element, and the answer addresses that sense. Its Celsius (356.73 °C) and Fahrenheit (674.11 °F) values match the gold. However, it gives 673.88 K, which contradicts the gold value of 629.88 K (356.73 + 273.15 = 629.88). Because a stated fact contradicts the gold, this counts as incorrect.

### deep_page-03 — INCORRECT
**Q:** What is the longest ship ever to transit the Panama Canal?

**A:** Wikipedia gives two answers, depending on whether you count the 2016 expansion. The longest ship recorded through the original locks was the ore-bulk-oil carrier San Juan Prospector (now called Marcona Prospector), at 296.57 m (973 ft) long [Panama Canal]. Since the new, larger locks opened in 2016, a longer ship has gone through: 366.47 m long, 48.23 m wide and with a 15 m draft. Wikipedia doesn't name that ship [Panama Canal].

The Panama Canal article still calls San Juan Prospector "the longest ship ever to transit the canal." That claim dates from before the expansion and is now out of date. The new locks allow ships up to 366 m (1,201 ft) long [Panamax].

Sources:
- [Panamax] "The longest ship ever to transit the original locks was San Juan Prospector, now Marcona Prospector, an ore-

judges: {'claude-opus-5-5': 'INCORRECT'} · checks: {'searched': True} · tools: 3
- *claude-opus-5-5*: The answer says San Juan Prospector holds the record only for the original locks. It then claims that a longer, unnamed ship has transited since the expansion and calls the San Juan Prospector claim out of date, which contradicts the gold target.
