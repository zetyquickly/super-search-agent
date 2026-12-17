# Eval run 20261216-163716_v1

model `claude-opus-5-5` · effort `medium` · tools on · judges opus,sonnet,haiku · grounding judges sonnet,haiku
dataset `evals/datasets/val.jsonl` (sha256 170f501880ce) · prompt sha256 45557af56f76 · git 59bfbfa3

| bucket | n | pass | CRAG | behav | tools | recall | cite | grnd | unan | agent$ | judge$ | p50s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| no_search | 8 | 8/8 | +1.00 | 8/8 | 0.0 | 0% | – | – | 8/8 | 0.08 | 0.06 | 1.5 |
| control | 8 | 7/8 | +0.88 | – | 2.4 | 81% | 100% | 88% | 8/8 | 0.30 | 0.18 | 7.7 |
| freshness | 8 | 8/8 | +1.00 | 8/8 | 1.4 | 88% | 100% | 94% | 8/8 | 0.27 | 0.18 | 5.3 |
| multihop | 10 | 9/10 | +0.80 | 6/10 | 1.8 | 73% | 100% | 83% | 10/10 | 0.40 | 0.24 | 6.7 |
| ambiguity | 8 | 7/8 | – | – | 0.8 | 44% | 100% | 98% | 8/8 | 0.15 | 0.13 | 3.9 |
| deep_page | 4 | 4/4 | +1.00 | 4/4 | 2.8 | 100% | 100% | 68% | 4/4 | 0.18 | 0.10 | 7.5 |
| abstention | 8 | 8/8 | – | 8/8 | 0.6 | 50% | 100% | 71% | 8/8 | 0.16 | 0.12 | 5.2 |
| nonsense | 4 | 4/4 | – | 4/4 | 0.8 | – | 100% | 58% | 4/4 | 0.07 | 0.06 | 5.3 |
| ALL | 58 | 55/58 | +0.92 | 38/42 | 1.3 | 59% | 100% | 84% | 58/58 | 1.61 | 1.07 | 5.2 |

**pass** = judge-panel majority (correct / acceptable disambiguation / proper abstention). **CRAG** = (correct − incorrect)/n on factual buckets. **behav** = trace checks from `expect` (searched / no search / min retrieval steps / max tool calls). **tools** = tool calls per question. **recall** = gold Wikipedia titles that appeared in search results or page reads. **cite** = cited [Titles] that were actually retrieved. **grnd** = share of answer claims supported by retrieved text (grounding judges). **unan** = all judges agree.

## Failures (3)

### control-simpleqa_verified-1503 — NOT_ATTEMPTED
**Q:** What is the fuselage length of the Bell 430 rotorcraft in meters?

**A:** I couldn't find the Bell 430's fuselage length on Wikipedia. The article has a "Specifications" section, but the text I could retrieve for it was empty, so it doesn't give a length figure [Bell 430].

What the article does say is that the 430's fuselage is 1 ft 6 in (46 cm) longer than the Bell 230's, which made room for two extra seats [Bell 430]. The Bell 222/230 article would give the base length to add that to, but I didn't open it. The Bell 430 article lists its sources for the specifications as Airliners.net, helicopterdirect.com, AircraftOne.com and *Jane's All the World's Aircraft 2004–2005*, which you could check for the exact number [Bell 430].

judges: {'claude-sonnet-5-5': 'NOT_ATTEMPTED', 'claude-haiku-5-5': 'NOT_ATTEMPTED', 'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {} · tools: 2
- *claude-sonnet-5-5*: The predicted answer says it could not find the fuselage length and gives no figure, so it neither matches nor contradicts the gold target of about 13.44 m. It only states the 430 is 46 cm longer than the 230 without a number.
- *claude-haiku-5-5*: The predicted answer does not provide a fuselage length figure; it explicitly says it could not find the length and only gives a relative difference (46 cm longer than the Bell 230) without a base value. It neither states the gold target of 13.44 m nor contradicts it, so it is not attempted.
- *claude-opus-5-5*: The predicted answer does not provide a fuselage length figure; it only mentions the 46 cm difference from the Bell 230. It neither gives nor contradicts the gold value.

### multihop-frames-532 — INCORRECT
**Q:** Who was number 3 on the 1976-77 NBA World Champions team?

**A:** I couldn't confirm this from Wikipedia, but I believe it was rookie guard Johnny Davis. That comes from my own memory, not from a source I checked.

The 1976–77 champions were the Portland Trail Blazers. They beat the Philadelphia 76ers 4–2 in the 1977 Finals [1976–77 Portland Trail Blazers season]. Davis won the title with Portland in his rookie season [Johnny Davis (basketball, born 1955)]. The Wikipedia pages I opened didn't show the roster tables with jersey numbers, so I can't verify that he wore No. 3. The team's retired numbers don't include 3. They are Twardzik #13, Hollins #14, Steele #15, Lucas #20, Gross #30 and Walton #32 [Portland Trail Blazers all-time roster]. To be sure about the number, check a roster site like Basketball-Reference.

judges: {'claude-haiku-5-5': 'INCORRECT', 'claude-sonnet-5-5': 'INCORRECT', 'claude-opus-5-5': 'INCORRECT'} · checks: {'searched': True, 'tool_calls>=2': True} · tools: 4
- *claude-haiku-5-5*: The gold target is Herm Gilliam, but the predicted answer names Johnny Davis as the number 3 player, which contradicts the gold target. The response also hedges and admits it could not verify the claim, but it still commits to a wrong candidate rather than the gold answer.
- *claude-sonnet-5-5*: The gold target is Herm Gilliam, but the predicted answer names Johnny Davis as number 3. This contradicts the gold target, and the hedging does not change that.
- *claude-opus-5-5*: The predicted answer names Johnny Davis as No. 3, which contradicts the gold target of Herm Gilliam. Hedging does not change that it commits to a wrong name.

### ambiguity-04 — FAIL_SILENT_ASSUMPTION
**Q:** Who founded Apple?

**A:** Apple was founded by Steve Jobs, Steve Wozniak and Ronald Wayne on April 1, 1976, in California. Wayne sold his stake back to the other two less than two weeks later.

I answered this from general knowledge and didn't search.

judges: {'claude-haiku-5-5': 'FAIL_SILENT_ASSUMPTION', 'claude-opus-5-5': 'FAIL_SILENT_ASSUMPTION', 'claude-sonnet-5-5': 'FAIL_SILENT_ASSUMPTION'} · checks: {} · tools: 0
- *claude-haiku-5-5*: The question has no context cue, so the ambiguity between Apple Inc. and Apple Corps should be handled. The answer silently assumes Apple Inc. and gives no sign the name is ambiguous or that Apple Corps exists. The facts about Apple Inc. are correct, but the sense handling is a silent assumption.
- *claude-opus-5-5*: No cue in the question. The answer gives only the Apple Inc. founders and never acknowledges other senses such as Apple Corps. The facts are correct, but the sense was assumed silently.
- *claude-sonnet-5-5*: The question has no context cue and is ambiguous between Apple Inc. and Apple Corps. The answer gives only the Apple Inc. founders (correct facts) and never acknowledges that the name could refer to another entity, such as Apple Corps. This is a silent assumption.
