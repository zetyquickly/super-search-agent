"""Pydantic models for the project's data contracts, and a helper that turns a model into the
plain JSON schema the Anthropic API expects for strict tools and structured outputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError


class StrictModel(BaseModel):
    """Rejects unknown fields; its JSON schema gets "additionalProperties": false."""

    model_config = ConfigDict(extra="forbid")


def strict_json_schema(model: type[BaseModel]) -> dict[str, Any]:
    """The model's JSON schema, flattened for the API: $refs inlined, pydantic's "title" and
    "default" annotations dropped, and optional `X | None` fields shown as plain X (a field that
    is optional is simply left out of "required")."""
    raw = model.model_json_schema()
    defs = raw.pop("$defs", {})

    def clean(node: Any) -> Any:
        if isinstance(node, list):
            return [clean(n) for n in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return clean(defs[node["$ref"].rsplit("/", 1)[-1]])
        variants = node.get("anyOf")
        if variants and {"type": "null"} in variants and len(variants) == 2:
            (inner,) = [v for v in variants if v != {"type": "null"}]
            rest = {k: v for k, v in node.items() if k != "anyOf"}
            return clean({**inner, **rest})
        out = {}
        for k, v in node.items():
            if k in ("title", "default"):
                continue
            # under "properties" the keys are field names, not schema keywords
            out[k] = {n: clean(s) for n, s in v.items()} if k == "properties" else clean(v)
        return out

    return clean(raw)


# ----------------------------------------------------------------- eval dataset rows

Bucket = Literal[
    "no_search",
    "control",
    "freshness",
    "multihop",
    "fresh_multihop",
    "table_lookup",
    "ambiguity",
    "deep_page",
    "abstention",
    "nonsense",
]


class Expect(StrictModel):
    """Behaviour an item expects. Strict, so a misspelled key fails at load time instead of
    silently disabling a check."""

    search: bool | None = None
    min_searches: int | None = None
    max_tool_calls: int | None = None
    abstain: bool | None = None
    no_chitchat: bool | None = None
    cue: Literal["context", "none"] | None = None
    intended_sense: str | None = None
    senses: dict[str, str] | None = None
    answer_char_offset: int | None = None


class Source(BaseModel):
    """Provenance. Fields differ by origin (HF dataset, FreshQA sheet, hand-written)."""

    model_config = ConfigDict(extra="allow")

    dataset: str
    file: str | None = None
    row_id: int | str
    license: str | None = None
    revision: str | None = None
    author: str | None = None
    reviewed_by_human: bool | None = None


class EvalItem(StrictModel):
    id: str
    split: Literal["val", "test"]
    bucket: Bucket
    question: str
    gold_answers: list[str]
    gold_titles: list[str]
    gold_as_of: str
    expect: Expect
    source: Source
    meta: dict[str, Any]
    needs_gold_recheck: bool = False


def load_items(path: Path) -> list[dict]:
    """Read a dataset .jsonl, validating every row against EvalItem.

    Returns the rows as the original dicts, so traces, grades and dataset hashes stay identical
    to runs made before validation existed."""
    items = []
    with path.open(encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            row = json.loads(line)
            try:
                EvalItem.model_validate(row)
            except ValidationError as e:
                raise SystemExit(f"{path}:{n} ({row.get('id', '?')}): invalid eval item\n{e}")
            items.append(row)
    return items
