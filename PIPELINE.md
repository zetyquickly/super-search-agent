User experience of the our agent.

1. user: "Who was the first King of Anatolia?" 

Gather Data:
* query1:"anatollia" -> <select page candidates> -> 
    ead_pages(["page1", ...]) -> <at this moment we have full content> -> 
* query2:"anatollian kings" -> ... 

Propose an answer:
* <pages fed as context to Claude> -> answer1:"the kings name was ... we know he ruled ... [sources]"

Judging Step:
* <the question, the answer, the reasoning is fed to LLM> ->
correctedAnswer1 returned


There might be questions:
1. one search response
2. multi-hop: (search -> fetch -> summarize) loop
3. ambiguous questions (same name for multiple object classes)
4. friendly trolling - abstention is required in case someone asks unanswerable question

