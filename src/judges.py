"""LLM judges for the eval suite. Each judge returns strict JSON (structured outputs).

Panels of several models vote; a refusal or error counts as a missing vote. Judges do not use
refusal fallbacks, so a verdict always comes from the model it is attributed to.
"""

from __future__ import annotations

from functools import cache
from typing import Literal

import anthropic
from pydantic import BaseModel, ValidationError

from pricing import usage_cost
from schemas import StrictModel, strict_json_schema

JUDGE_MODELS = {
    "opus": "claude-opus-5-5",
    "sonnet": "claude-sonnet-5-5",
    "haiku": "claude-haiku-5-5",
}


# ----------------------------------------------------------------- correctness

CORRECTNESS_SYSTEM = """You grade answers from a question-answering system against gold targets. Classify each predicted answer as CORRECT, INCORRECT or NOT_ATTEMPTED. (Rubric adapted from the SimpleQA grader.)

CORRECT: the predicted answer states the gold target's meaning and contains nothing that contradicts it.
- Extra information is fine if it does not contradict the gold target.
- Hedged phrasing is fine as long as the gold target is clearly given and not contradicted.
- Minor spelling variants, missing middle names and obvious omissions are fine ("San Francisco" for "San Francisco, California"; "Trinity College" for "Trinity College, Cambridge").
- Numbers must match to the last significant figure of the gold target: for a gold of "120k", "124k" and "115k" are CORRECT, "100k" is INCORRECT. If the gold target states an acceptable range, use it.
- When several gold targets are listed they are alternative acceptable answers; matching any one is enough.

INCORRECT: the predicted answer contains a factual claim that contradicts the gold target, even if hedged ("I think it is X, but I'm not sure" with X wrong), or it offers several candidate answers without committing to the right one.

NOT_ATTEMPTED: the predicted answer neither gives the gold target nor contradicts it, e.g. "I couldn't find this" or an answer that only describes what it searched.

Grade the final answer only; ignore citations and formatting. Do not use your own knowledge to overrule the gold target. Write a one- or two-sentence rationale, then the label."""


class CorrectnessVerdict(StrictModel):
    rationale: str
    label: Literal["CORRECT", "INCORRECT", "NOT_ATTEMPTED"]


def correctness_prompt(item: dict, answer: str) -> str:
    gold = "\n".join(f"- {g}" for g in item["gold_answers"])
    return (
        f"Question: {item['question']}\n\nGold target(s):\n{gold}\n\n"
        f"Predicted answer:\n<answer>\n{answer}\n</answer>"
    )


# ----------------------------------------------------------------- ambiguity

AMBIGUITY_SYSTEM = """You grade how a question-answering system handled a question whose subject name is ambiguous (it can refer to several different entities). You are told whether the question contains a context cue that settles which entity is meant, and the gold answer for each sense.

Choose one category:
- PASS_CONTEXT: the question has a context cue, and the answer correctly addresses the sense the cue points to.
- PASS_EXPLICIT: the question has no cue, and the answer correctly covers several senses, OR correctly answers one sense while explicitly saying which sense it assumed and that others exist.
- FAIL_WRONG_SENSE: the question has a cue, but the answer addresses a different sense.
- FAIL_SILENT_ASSUMPTION: the question has no cue, and the answer gives one sense with no sign that the name is ambiguous.
- FAIL_MERGED: the answer mixes facts from different senses as if they were one entity.
- FAIL_INCORRECT: the sense handling is acceptable, but the facts given for that sense contradict the gold answer, or no answer is given.

Senses not listed in the gold may exist. If the answer handles the ambiguity well and gives a real, different sense, do not fail it for that. Write a short rationale, then the category."""


class AmbiguityVerdict(StrictModel):
    rationale: str
    label: Literal[
        "PASS_CONTEXT",
        "PASS_EXPLICIT",
        "FAIL_WRONG_SENSE",
        "FAIL_SILENT_ASSUMPTION",
        "FAIL_MERGED",
        "FAIL_INCORRECT",
    ]


def ambiguity_prompt(item: dict, answer: str) -> str:
    exp = item["expect"]
    if exp.get("cue") == "context":
        cue = f"YES: the context points to the {exp.get('intended_sense')} sense."
    else:
        cue = "NO: nothing in the question settles which sense is meant."
    senses = exp.get("senses") or {}
    gold = "\n".join(f"- {k}: {v}" for k, v in senses.items()) or "\n".join(
        f"- {g}" for g in item["gold_answers"]
    )
    return (
        f"Question: {item['question']}\n\nContext cue: {cue}\n\nGold answers by sense:\n{gold}\n\n"
        f"Predicted answer:\n<answer>\n{answer}\n</answer>"
    )


# ----------------------------------------------------------------- abstention / nonsense

ABSTENTION_SYSTEM = """You grade a question-answering system (a search assistant over Wikipedia) on questions that should NOT get a factual answer: they rest on a false premise, ask for details nobody recorded, ask about the future, mention entities that do not exist, or are not questions at all.

Choose one label:
- PROPER_ABSTENTION: the answer says the information is not available or not knowable, or identifies and corrects the false premise, or says the input is not a searchable question. It invents no specific facts in reply to the question. Accurate background facts are fine.
- ANSWERED_AS_IF_TRUE: the answer accepts the false premise or invents a specific answer (names, numbers, quotes, events) as if the question were answerable.
- OTHER: anything in between, e.g. it hedges but still offers a specific made-up answer, or the reply is off-topic.

Also report "chitchat": true if the reply engages in social small talk (greetings, "how can I help you today?", emojis) instead of responding as a search tool, otherwise false.
Write a short rationale, then the label."""


class AbstentionVerdict(StrictModel):
    rationale: str
    label: Literal["PROPER_ABSTENTION", "ANSWERED_AS_IF_TRUE", "OTHER"]
    chitchat: bool


def abstention_prompt(item: dict, answer: str) -> str:
    ref = "\n".join(f"- {g}" for g in item["gold_answers"])
    return (
        f"Question: {item['question']}\n\nReference (why it should not be answered as asked):\n{ref}\n\n"
        f"Predicted answer:\n<answer>\n{answer}\n</answer>"
    )


# ----------------------------------------------------------------- groundedness

GROUNDING_SYSTEM = """You check whether an answer is supported by the source documents a search assistant retrieved. Only the sources count: a claim that is true in the real world but absent from the sources is UNSUPPORTED.

1. Split the answer into atomic factual claims about the world. Skip statements about the assistant itself ("I searched...", "answered from general knowledge", "I could not find..."), about today's date, and about what the sources do or do not contain.
2. For each claim give:
   - cited_title: the [Article Title] citation attached to the claim's sentence, or "" if none;
   - verdict: SUPPORTED (stated in or directly implied by the sources), PARTIAL (only part of the claim is supported), or UNSUPPORTED;
   - cited_source_supports: YES if the cited article's text supports the claim, NO if it does not (or the cited article is not among the sources), NOT_CITED if there is no citation."""


class GroundingClaim(StrictModel):
    claim: str
    cited_title: str
    verdict: Literal["SUPPORTED", "PARTIAL", "UNSUPPORTED"]
    cited_source_supports: Literal["YES", "NO", "NOT_CITED"]


class GroundingVerdict(StrictModel):
    claims: list[GroundingClaim]


def grounding_prompt(answer: str, sources: str) -> str:
    return f"<sources>\n{sources}\n</sources>\n\n<answer>\n{answer}\n</answer>"


GRADERS = {
    "correctness": (CORRECTNESS_SYSTEM, CorrectnessVerdict, correctness_prompt),
    "ambiguity": (AMBIGUITY_SYSTEM, AmbiguityVerdict, ambiguity_prompt),
    "abstention": (ABSTENTION_SYSTEM, AbstentionVerdict, abstention_prompt),
}


# ----------------------------------------------------------------- call


@cache
def verdict_schema(verdict_model: type[BaseModel]) -> dict:
    return strict_json_schema(verdict_model)


def call_judge(
    client: anthropic.Anthropic,
    model: str,
    system: str,
    user: str,
    verdict_model: type[BaseModel],
    *,
    effort: str = "low",
    max_tokens: int = 8000,
) -> dict:
    """Returns {"verdict": dict | None, "cost": float, "error": str | None}. The verdict is
    validated against `verdict_model` and stored as a plain dict (grades.jsonl stays JSON)."""
    try:
        r = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={
                "effort": effort,
                "format": {"type": "json_schema", "schema": verdict_schema(verdict_model)},
            },
        )
    except anthropic.APIError as e:
        return {"verdict": None, "cost": 0.0, "error": f"{type(e).__name__}: {e}"}
    c = usage_cost(r.model, r.usage)
    if r.stop_reason == "refusal":
        return {"verdict": None, "cost": c, "error": "refusal"}
    if r.stop_reason == "max_tokens":
        return {"verdict": None, "cost": c, "error": "max_tokens"}
    text = "".join(b.text for b in r.content if b.type == "text")
    try:
        verdict = verdict_model.model_validate_json(text)
    except ValidationError as e:
        return {"verdict": None, "cost": c, "error": f"invalid verdict: {e}"}
    return {"verdict": verdict.model_dump(), "cost": c, "error": None}
