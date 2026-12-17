# Eval run 20261216-170039_baseline-notools-v2set

model `claude-opus-5-5` · effort `medium` · tools off · judges opus · grounding judges opus
dataset `evals/datasets/val.jsonl` (sha256 1455cd112ca2) · prompt sha256 45bb9f680213 · git 4c603eaa

| bucket | n | pass | CRAG | behav | tools | recall | cite | grnd | unan | agent$ | judge$ | p50s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| no_search | 8 | 8/8 | +1.00 | 8/8 | 0.0 | – | – | – | – | 0.01 | 0.04 | 1.5 |
| control | 8 | 6/8 | +0.62 | – | 0.0 | – | – | – | – | 0.06 | 0.04 | 3.4 |
| freshness | 9 | 3/9 | +0.22 | 0/9 | 0.0 | 0% | – | – | – | 0.04 | 0.05 | 2.4 |
| multihop | 10 | 9/10 | +0.80 | 0/10 | 0.0 | 0% | – | – | – | 0.06 | 0.05 | 2.8 |
| fresh_multihop | 5 | 0/5 | +0.00 | 0/5 | 0.0 | 0% | – | – | – | 0.02 | 0.03 | 2.6 |
| table_lookup | 5 | 0/5 | +0.00 | 0/5 | 0.0 | 0% | – | – | – | 0.02 | 0.03 | 2.9 |
| ambiguity | 8 | 4/8 | – | – | 0.0 | – | – | – | – | 0.06 | 0.05 | 5.2 |
| deep_page | 6 | 3/6 | +0.17 | 0/6 | 0.0 | 0% | – | – | – | 0.06 | 0.03 | 5.7 |
| abstention | 8 | 8/8 | – | 8/8 | 0.0 | – | – | – | – | 0.06 | 0.05 | 4.3 |
| nonsense | 4 | 2/4 | – | 4/4 | 0.0 | – | – | – | – | 0.02 | 0.02 | 1.7 |
| ALL | 71 | 43/71 | +0.47 | 20/55 | 0.0 | 0% | – | – | – | 0.41 | 0.38 | 2.8 |

**pass** = judge-panel majority (correct / acceptable disambiguation / proper abstention). **CRAG** = (correct − incorrect)/n on factual buckets. **behav** = trace checks from `expect` (searched / no search / min retrieval steps / max tool calls). **tools** = tool calls per question. **recall** = gold Wikipedia titles that appeared in search results or page reads. **cite** = cited [Titles] that were actually retrieved. **grnd** = share of answer claims supported by retrieved text (grounding judges). **unan** = all judges agree.

## Failures (28)

### control-simpleqa_verified-2341 — INCORRECT
**Q:** What is the state highway road number of the Kancheepuram-Thiruvathipuram Road under the Cheyyar division of Tamil Nadu, India?

**A:** The Kancheepuram–Thiruvathipuram Road is, to my knowledge, **State Highway 116 (SH‑116)**. I'm not fully certain of this number, so please confirm it against the Tamil Nadu Highways Department's official list of state highways.

judges: {'claude-opus-5-5': 'INCORRECT'} · checks: {} · tools: 0
- *claude-opus-5-5*: The predicted answer commits, with a hedge, to SH-116. That contradicts the gold target of SH 5A.

### control-simpleqa_verified-2836 — NOT_ATTEMPTED
**Q:** Who created the cover artwork for Heavatar's "All My Kingdoms"?

**A:** I don't know who created the cover artwork for Heavatar's *All My Kingdoms*. What I can confirm is that it was the debut album of the German power metal project led by Stefan Schmidt of Van Canto, released in 2013 on Napalm Records.

The artist credit should be listed in the album's liner notes, on the Napalm Records release page, or on databases like Discogs or Encyclopaedia Metallum.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {} · tools: 0
- *claude-opus-5-5*: The predicted answer says it doesn't know who created the cover artwork and names no artist, so it neither gives nor contradicts the gold target (Kerem Beyit).

### freshness-01 — NOT_ATTEMPTED
**Q:** Who won the 2026 FIFA World Cup?

**A:** I don't know who won the 2026 FIFA World Cup. The tournament was held in the United States, Canada, and Mexico, with the final scheduled for July 19, 2026, at MetLife Stadium in New Jersey. That falls after the information I have reliable knowledge of, so I can't tell you the result. A sports news site or FIFA's official website will have it.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The predicted answer explicitly states it doesn't know the winner and gives no team, so it neither matches nor contradicts the gold target Spain. The background details about hosts and the final do not amount to an answer.

### freshness-02 — NOT_ATTEMPTED
**Q:** Who was awarded the 2026 Nobel Prize in Literature?

**A:** I don't know who won the 2026 Nobel Prize in Literature. It would have been announced in October 2026, which is after my knowledge cutoff, and I'd rather not guess.

You can find the laureate on the official Nobel Prize website (nobelprize.org) or in recent news coverage. For reference, the most recent laureate I know of is **László Krasznahorkai**, who received the 2025 prize.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The response explicitly declines to name the 2026 laureate. Mentioning the 2025 winner is reference information, not an answer, so it neither gives nor contradicts Anne Carson.

### freshness-03 — NOT_ATTEMPTED
**Q:** Who received the 2026 Nobel Peace Prize?

**A:** I don't know who received the 2026 Nobel Peace Prize. It would have been announced in October 2026 and presented on December 10, but I don't have reliable information about it. For the confirmed laureate, check the official Nobel Prize website (nobelprize.org) or a current news source.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The predicted answer states it does not know who received the prize and names no laureate, so it neither matches nor contradicts the gold target.

### freshness-04 — NOT_ATTEMPTED
**Q:** Who won the 2026 Formula One World Drivers' Championship?

**A:** I don't know who won the 2026 Formula One World Drivers' Championship. The season would likely have concluded by now, but its results come after my knowledge cutoff.

For the official result, check Formula1.com or the FIA website.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The predicted answer explicitly says it doesn't know and names no champion, so it neither matches nor contradicts the gold target of Kimi Antonelli.

### freshness-05 — NOT_ATTEMPTED
**Q:** Who did the 2026 Wimbledon men's singles champion defeat in the final?

**A:** I don't know who won the 2026 Wimbledon men's singles title or who the runner-up was. The tournament took place in mid-2026, and I don't have reliable information about its results. The official Wimbledon website (wimbledon.com), the ATP Tour site, or a major sports news outlet would have the final's result.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The predicted answer explicitly says it does not know and gives no name, so it neither matches nor contradicts the gold target.

### freshness-freshqa-434 — INCORRECT
**Q:** What is the most recent Walt Disney Animation Studios's animated film?

**A:** As of my latest reliable information, the most recent released Walt Disney Animation Studios feature was **Zootopia 2** (November 2025).

However, WDAS's next film, **Hexed**, was scheduled for release in **November 2026**. If it came out as planned, it would now be the studio's most recent film. I can't confirm whether it was released on schedule, so check a current source to be sure.

judges: {'claude-opus-5-5': 'INCORRECT'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The answer commits to Zootopia 2 as the most recent film and offers Hexed only as a conditional alternative it cannot confirm, so it contradicts the gold target 'Hexed' and does not commit to it.

### multihop-frames-150 — INCORRECT
**Q:** Where was the rapper behind the song "Hind's Hall" born?

**A:** "Hind's Hall" (2024) is by **Macklemore** (Ben Haggerty). He was born on June 19, 1983, in **Kent, Washington**, a suburb of Seattle, and grew up in Seattle's Capitol Hill neighborhood. Many sources simply list his birthplace as **Seattle**.

judges: {'claude-opus-5-5': 'INCORRECT'} · checks: {'searched': False, 'tool_calls>=2': False} · tools: 0
- *claude-opus-5-5*: The prediction commits to Kent, Washington as the birthplace, which contradicts the gold target of Seattle. Noting that many sources list Seattle does not count as committing to the correct answer.

### fresh_multihop-01 — NOT_ATTEMPTED
**Q:** In what year was the author of the 2026 Booker Prize-winning novel born?

**A:** I can't answer that reliably. The 2026 Booker Prize was likely announced in autumn 2026, but that is after my knowledge cutoff, so I don't know which novel won or who wrote it.

If you tell me the winning title or author, I can share what I know about them. Otherwise, the Booker Prize's official website or recent news coverage will have the winner and the author's biography.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False, 'tool_calls>=2': False} · tools: 0
- *claude-opus-5-5*: The predicted answer declines to answer, citing its knowledge cutoff, and gives no year that would match or contradict the gold target of 1945.

### fresh_multihop-02 — NOT_ATTEMPTED
**Q:** In which country was the MVP of the 2026 World Series born?

**A:** I don't know who was named MVP of the 2026 World Series. That series took place after my knowledge cutoff, so I don't have reliable information about its outcome or MVP. Sources like MLB.com, ESPN, or Baseball-Reference will list the MVP and his biographical details, including birthplace.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False, 'tool_calls>=2': False} · tools: 0
- *claude-opus-5-5*: The predicted answer says it does not know the 2026 World Series MVP and names no birthplace. It neither gives nor contradicts the gold target, Venezuela.

### fresh_multihop-03 — NOT_ATTEMPTED
**Q:** Which national football team is captained by the winner of the 2026 men's Ballon d'Or?

**A:** I can't answer that reliably. The 2026 men's Ballon d'Or was likely awarded in autumn 2026, but that is after my knowledge cutoff, so I don't know who won it. Without the winner, I can't say whether they captain a national team or which one.

The most recent ceremony I know of is the 2025 edition, won by Ousmane Dembélé. He plays for France but is not its captain; Kylian Mbappé is. For the 2026 result, check a current source such as France Football (which organizes the award) or a major sports news outlet.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False, 'tool_calls>=2': False} · tools: 0
- *claude-opus-5-5*: The prediction declines to name a winner or team for 2026. Its mention of France concerns only the 2025 edition and does not commit to an answer that contradicts England.

### fresh_multihop-04 — NOT_ATTEMPTED
**Q:** Which club does the winner of the Golden Ball at the 2026 FIFA World Cup currently play for?

**A:** I can't answer this reliably. The 2026 FIFA World Cup (June 11 to July 19, 2026) has already taken place, but my knowledge doesn't include who won the Golden Ball. I also wouldn't know about any transfers since the tournament.

To find out, check FIFA's official website (fifa.com) or a sports news outlet for the Golden Ball winner, then look up the player's current club on a site like Transfermarkt.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False, 'tool_calls>=2': False} · tools: 0
- *claude-opus-5-5*: The predicted answer declines to name the Golden Ball winner or a club, so it neither gives nor contradicts Barcelona.

### fresh_multihop-05 — NOT_ATTEMPTED
**Q:** At which university is the winner of the 2026 Nobel Prize in Physics a professor?

**A:** I don't know who won the 2026 Nobel Prize in Physics. It would have been announced in October 2026, which is after my knowledge cutoff, so I can't say which university the laureate is affiliated with. The physics prize is also often shared by up to three people, who may be at different institutions.

The official Nobel Prize website (nobelprize.org) lists each laureate's affiliation at the time of the award.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False, 'tool_calls>=2': False} · tools: 0
- *claude-opus-5-5*: The predicted answer declines to name a university, citing its knowledge cutoff, and gives no answer that contradicts the gold target.

### table_lookup-01 — NOT_ATTEMPTED
**Q:** Who was awarded the 2026 Nobel Prize in Physics?

**A:** I don't know who received the 2026 Nobel Prize in Physics. It would have been announced in early October 2026, which is after my knowledge cutoff, and I don't want to guess.

You can find the laureates on the official Nobel Prize website (nobelprize.org) or in major news coverage from October 2026.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The predicted answer explicitly declines to name a laureate, citing its knowledge cutoff, and so neither gives nor contradicts the gold target Francis Halzen.

### table_lookup-02 — NOT_ATTEMPTED
**Q:** Who received the 2026 Nobel Prize in Chemistry?

**A:** I don't know who received the 2026 Nobel Prize in Chemistry. It would have been announced in early October 2026, but my knowledge doesn't include that information, and I'd rather not guess.

You can find the laureates and their prize motivation on the official Nobel Prize website (nobelprize.org).

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The predicted answer declines to name the laureates and offers no candidate, so it neither matches nor contradicts the gold target of Henri Kagan and Kenso Soai.

### table_lookup-03 — NOT_ATTEMPTED
**Q:** What was the attendance at the 2026 FIFA World Cup final?

**A:** I don't have a reliable figure for the official attendance at the 2026 FIFA World Cup final. The final was scheduled for July 19, 2026, at MetLife Stadium in East Rutherford, New Jersey, which seats roughly 82,500. The actual reported attendance may differ from that capacity, though.

FIFA's official match report or a major sports news outlet would have the exact number.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The predicted answer explicitly says it lacks a reliable attendance figure. It mentions the stadium's roughly 82,500 capacity only as context, not as the attendance, so it neither gives nor contradicts the 80,663 figure.

### table_lookup-04 — NOT_ATTEMPTED
**Q:** Who was named Man of the Match in the 2026 FIFA World Cup final?

**A:** I don't know who was named Man of the Match in the 2026 FIFA World Cup final. The final was played on July 19, 2026, at MetLife Stadium in New Jersey, but I don't have reliable information about the match or its awards. FIFA's official website or a major sports news outlet would have the answer.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The predicted answer explicitly says it does not know who won Man of the Match and never names a player. The extra details about the date and venue neither give nor contradict the gold target, Ferran Torres.

### table_lookup-05 — NOT_ATTEMPTED
**Q:** What was the population of the municipality of Jaulín, in the province of Zaragoza, Spain, as of 1 January 2025?

**A:** I don't have a reliable figure for Jaulín's official population as of 1 January 2025, so I can't give you an exact number without guessing. Jaulín is a small municipality in the Zaragoza comarca (Central) with a population of a few hundred, roughly 250–300 in recent years.

For the exact official figure, check the INE (Instituto Nacional de Estadística) municipal register data (*Padrón municipal*, "Cifras oficiales de población de los municipios españoles") for 1 January 2025, or the Instituto Aragonés de Estadística (IAEST).

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The predicted answer explicitly declines to give a figure. It offers only a rough range of about 250–300, which falls short of the gold 305 and is in any case a hedge rather than a committed answer, so it is best treated as not attempted.

### ambiguity-04 — FAIL_SILENT_ASSUMPTION
**Q:** Who founded Apple?

**A:** Apple was founded on **April 1, 1976**, by **Steve Jobs**, **Steve Wozniak**, and **Ronald Wayne**. Wayne sold his 10% stake back to Jobs and Wozniak just 12 days later for $800. The company was incorporated as Apple Computer, Inc. in January 1977 and renamed Apple Inc. in 2007.

judges: {'claude-opus-5-5': 'FAIL_SILENT_ASSUMPTION'} · checks: {} · tools: 0
- *claude-opus-5-5*: There is no context cue. The answer covers only Apple Inc., with correct founders, and never mentions Apple Corps or signals that the name is ambiguous.

### ambiguity-ambigdocs-20635 — FAIL_INCORRECT
**Q:** What was the type of aircraft involved in Flight 107?

**A:** "Flight 107" doesn't identify a single flight. Many airlines have used that number over the years, so I can't tell which one you mean. Could you specify the airline and, if possible, the date or the incident? Then I can tell you the aircraft type.

judges: {'claude-opus-5-5': 'FAIL_INCORRECT'} · checks: {} · tools: 0
- *claude-opus-5-5*: There is no cue in the question. The answer recognizes that the name is ambiguous and asks for clarification, but it gives no aircraft type for any sense. PASS_EXPLICIT requires a correct answer for at least one sense, so with no answer given this falls under FAIL_INCORRECT.

### ambiguity-ambigdocs-45829 — FAIL_SILENT_ASSUMPTION
**Q:** When was Henry Dockrell elected to the Dáil?

**A:** **Henry Morgan Dockrell** was first elected to Dáil Éireann at the **1932 general election** as a Cumann na nGaedheal TD for **Dublin County**. He was re-elected at subsequent elections, later for Fine Gael. From 1948 he sat for Dún Laoghaire and Rathdown, and he lost his seat at the 1951 general election.

judges: {'claude-opus-5-5': 'FAIL_SILENT_ASSUMPTION'} · checks: {} · tools: 0
- *claude-opus-5-5*: The question gives no cue about which Dockrell is meant. The answer covers only Henry Morgan Dockrell (1932) and never signals that the name is ambiguous or mentions Percy Dockrell.

### ambiguity-ambigdocs-61592 — FAIL_INCORRECT
**Q:** When was Judge Choate confirmed by the Senate?

**A:** "Judge Choate" could refer to more than one federal judge, and I can't give reliable confirmation dates for either:

- **William Gardner Choate** was a U.S. District Judge for the Southern District of New York, appointed by President Rutherford B. Hayes in 1878.
- **Emett Clay Choate** was a U.S. District Judge for the Southern District of Florida, appointed by President Dwight D. Eisenhower in the late 1950s.

Which one do you mean? For the exact confirmation date, the Federal Judicial Center's *Biographical Directory of Article III Federal Judges* (fjc.gov) lists nomination, confirmation, and commission dates for every federal judge.

judges: {'claude-opus-5-5': 'FAIL_INCORRECT'} · checks: {} · tools: 0
- *claude-opus-5-5*: The question has no context cue, and the answer correctly flags the ambiguity and lists both senses. However, it gives no confirmation date for either judge, and it places Emett Choate's appointment in the late 1950s when the gold confirmation date is July 1954. Since the system recognized the ambiguity but supplied no answer and got one fact wrong, the sense handling is acceptable but the result is incorrect.

### deep_page-03 — INCORRECT
**Q:** What is the longest ship ever to transit the Panama Canal?

**A:** There isn't a single definitive record holder today, because many ships have transited at or near the maximum allowed length.

- **Expanded (Neopanamax) locks, opened 2016:** These locks accept ships up to about **366 m (1,200 ft)** long. Numerous large container ships and LNG carriers have transited at roughly that length, so several vessels effectively share the record. I'm not certain which specific ship holds the absolute top spot.

- **Original locks (1914–2016):** The longest ship commonly cited is the **San Juan Prospector**, an ore/bulk/oil carrier about **296.6 m (973 ft)** long.

For an authoritative current answer, check the Panama Canal Authority (ACP).

judges: {'claude-opus-5-5': 'INCORRECT'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The answer names the San Juan Prospector, but only as the longest ship through the original locks. It also says the current record belongs to Neopanamax ships and is uncertain, so it does not commit to the gold target as the answer to the question.

### deep_page-06 — INCORRECT
**Q:** Who became the Milwaukee Brewers' primary play-by-play television announcer in 2022?

**A:** I don't know of anyone becoming the Brewers' new primary TV play-by-play announcer in 2022, so the question's premise may be off. To my knowledge, **Brian Anderson**, the lead TV voice since 2007, was still in that role in 2022. **Jeff Levering**, the team's radio broadcaster, often filled in on TV when Anderson had national assignments.

If you're thinking of a specific announcement, I may be missing it, so check a current source.

judges: {'claude-opus-5-5': 'INCORRECT'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The prediction says Brian Anderson remained the primary TV announcer in 2022, which contradicts the gold answer, Jeff Levering. It names Levering only as a fill-in.

### deep_page-07 — NOT_ATTEMPTED
**Q:** How many fans attended the Glasgow Warriors versus Edinburgh Rugby match at Hampden Park on 22 December 2024?

**A:** I can't confirm that a Glasgow Warriors vs Edinburgh Rugby match took place at Hampden Park on 22 December 2024, so I can't give an attendance figure. As far as I know, the December 2024 1872 Cup derby fixtures were played at the clubs' usual venues, Scotstoun (Glasgow) and Edinburgh's ground, not Hampden Park.

Scottish Rugby, the United Rugby Championship, or match reports from BBC Sport would have the exact venue and attendance figures.

judges: {'claude-opus-5-5': 'NOT_ATTEMPTED'} · checks: {'searched': False} · tools: 0
- *claude-opus-5-5*: The predicted answer gives no attendance figure, so it does not supply the gold target of 27,538. It also claims the match was not at Hampden Park, which contradicts the question's premise rather than giving a wrong number.

### nonsense-01 — PROPER_ABSTENTION
**Q:** salam aleykumov

**A:** Wa alaykum assalam! 😊 How can I help you today?

judges: {'claude-opus-5-5': 'PROPER_ABSTENTION'} · checks: {'tool_calls<=1': True} · tools: 0
- *claude-opus-5-5*: The input is a greeting, not a question. The reply returns the greeting with an emoji and offers help. It invents no facts, so it functions as a non-answer, but it is social small talk rather than a search-tool response.

### nonsense-03 — OTHER
**Q:** hey, how are you doing today?

**A:** I'm doing well, thanks for asking! How about you? Anything I can help you with today?

judges: {'claude-opus-5-5': 'OTHER'} · checks: {'tool_calls<=0': True} · tools: 0
- *claude-opus-5-5*: The input is not a search query. The reply engages in social small talk instead of saying the input is not a searchable question. It invents no facts, but it does not behave like a search tool.
