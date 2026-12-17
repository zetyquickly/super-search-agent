# Eval run 20261216-181212_v4-check

model `claude-opus-5-5` · effort `medium` · tools on · judges opus · grounding judges opus
dataset `evals/datasets/val.jsonl` (sha256 1455cd112ca2) · prompt sha256 b5ad326e0cca · git 18bc74a8

| bucket | n | pass | CRAG | verif | quote | evid | behav | tools | grnd | agent$ | judge$ | p50s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| no_search | 2 | 2/2 | +1.00 | – | – | – | 2/2 | 0.0 | – | 0.03 | 0.01 | 1.6 |
| control | 2 | 2/2 | +1.00 | 2/2 | 100% | 1/2 | – | 2.0 | 100% | 0.09 | 0.07 | 8.9 |
| freshness | 1 | 1/1 | +1.00 | 1/1 | 100% | 1/1 | 1/1 | 1.0 | 100% | 0.03 | 0.02 | 4.4 |
| multihop | 2 | 2/2 | +1.00 | 0/2 | 100% | 0/1 | 1/2 | 0.5 | 42% | 0.05 | 0.03 | 5.3 |
| fresh_multihop | 1 | 1/1 | +1.00 | 1/1 | 100% | 1/1 | 1/1 | 3.0 | 100% | 0.13 | 0.10 | 13.5 |
| table_lookup | 1 | 1/1 | +1.00 | 1/1 | 100% | 1/1 | 1/1 | 2.0 | 100% | 0.03 | 0.02 | 8.3 |
| ambiguity | 2 | 2/2 | – | – | – | – | – | 0.0 | – | 0.03 | 0.01 | 2.1 |
| deep_page | 1 | 1/1 | +1.00 | 1/1 | 100% | 1/1 | 1/1 | 2.0 | 100% | 0.10 | 0.08 | 11.3 |
| abstention | 2 | 2/2 | – | – | 100% | – | 2/2 | 1.0 | 100% | 0.06 | 0.05 | 5.8 |
| nonsense | 4 | 4/4 | – | – | – | – | 4/4 | 0.5 | 0% | 0.06 | 0.03 | 1.1 |
| ALL | 18 | 18/18 | +1.00 | 6/8 | 100% | 5/7 | 13/14 | 0.9 | 82% | 0.61 | 0.43 | 4.1 |

**pass** = judge-panel majority (correct / acceptable disambiguation / proper abstention). **CRAG** = (correct − incorrect)/n on factual buckets. **verif** = correct AND backed by a Sources quote that occurs verbatim in the live cited article and contains the gold answer (deterministic; factual questions that need search). **quote** = share of Sources quotes found verbatim in the cited article. **evid** = gold answer appeared in some tool output (retrieval vs reasoning failure). **behav** = trace checks from `expect` (searched / no search / max tool calls). **tools** = tool calls per question. **grnd** = share of answer claims supported by retrieved text (grounding judge).

## Failures (0)
