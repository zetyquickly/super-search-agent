"""Wikipedia QA agent: Claude + search_wikipedia / read_pages tools.

Usage:
    uv run python src/agent.py "Who won the 1921 Nobel Prize in Physics?"
    uv run python src/agent.py --demo
    uv run python src/agent.py            # interactive
"""

from __future__ import annotations

import argparse
import datetime as dt
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

import anthropic
from dotenv import load_dotenv
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from display import LiveTrace, console
from pricing import usage_cost
from tools import TOOLS, run_tool

SRC = Path(__file__).parent
load_dotenv(SRC.parent / ".env")

DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_EFFORT = "medium"
MAX_TOOL_ROUNDS = 8
# Models that return short progress notes between tool calls with thinking.display="updates".
PROGRESS_UPDATE_MODELS = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5")

EventSink = Callable[[str, dict], None]

_jinja = Environment(
    loader=FileSystemLoader(SRC), undefined=StrictUndefined, keep_trailing_newline=True
)


def render_system_prompt(template: str = "prompts.jinja", **kw) -> str:
    kw.setdefault("today", dt.date.today().isoformat())
    return _jinja.get_template(template).render(**kw)


@dataclass
class ToolCall:
    name: str
    input: dict
    output: str
    is_error: bool
    seconds: float


@dataclass
class AgentResult:
    question: str
    answer: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    stop_reason: str | None = None
    model: str = ""
    input_tokens: int = 0  # uncached input only
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0
    model_calls: int = 0
    progress_updates: list[str] = field(default_factory=list)

    @property
    def searched(self) -> bool:
        return bool(self.tool_calls)


def run_agent(
    question: str,
    *,
    model: str = DEFAULT_MODEL,
    effort: str = DEFAULT_EFFORT,
    system: str | None = None,
    client: anthropic.Anthropic | None = None,
    max_tool_rounds: int = MAX_TOOL_ROUNDS,
    on_event: EventSink | None = None,
    use_tools: bool = True,
) -> AgentResult:
    """Run the tool loop. on_event(name, data) receives model_start / model_done /
    tool_start / tool_done events for live display."""
    client = client or anthropic.Anthropic()
    system = system or render_system_prompt()
    emit = on_event or (lambda *_: None)
    messages: list[dict] = [{"role": "user", "content": question}]
    result = AgentResult(question=question, answer="", model=model)
    t0 = time.perf_counter()

    # Re-run on a fallback model if a safety classifier declines the request.
    betas = ["server-side-fallback-2026-07-01"]
    extra = {}
    if model.startswith(PROGRESS_UPDATE_MODELS):
        # Ask for the model's short between-tool-call progress notes (reasoning stays hidden).
        betas.append("thinking-display-updates-2026-08-18")
        extra["thinking"] = {"type": "adaptive", "display": "updates"}

    for round_ in range(max_tool_rounds + 1):
        # On the last round, take tools away so the model must answer with what it has.
        last = round_ == max_tool_rounds
        emit(
            "model_start",
            {"round": round_ + 1, "model": model, "tools_allowed": use_tools and not last},
        )
        tool_args = (
            {"tools": TOOLS, "tool_choice": {"type": "none"} if last else {"type": "auto"}}
            if use_tools
            else {}
        )
        t = time.perf_counter()
        response = client.beta.messages.create(
            model=model,
            max_tokens=16000,
            system=system,
            messages=messages,
            output_config={"effort": effort},
            # Each round resends the whole conversation; cache it so reruns of the prefix
            # are billed at the cache-read rate.
            cache_control={"type": "ephemeral"},
            betas=betas,
            fallbacks="default",
            **tool_args,
            **extra,
        )
        u = response.usage
        result.model_calls += 1
        result.input_tokens += u.input_tokens
        result.output_tokens += u.output_tokens
        result.cache_write_tokens += u.cache_creation_input_tokens or 0
        result.cache_read_tokens += u.cache_read_input_tokens or 0
        result.cost_usd += usage_cost(response.model, u)
        result.stop_reason = response.stop_reason
        result.model = response.model
        messages.append({"role": "assistant", "content": response.content})

        updates = [
            b.thinking.strip()
            for b in response.content
            if b.type == "thinking" and b.thinking.strip()
        ]
        result.progress_updates += updates
        fallbacks = [
            f"{b.from_.model} declined; {b.to.model} continued"
            for b in response.content
            if b.type == "fallback"
        ]
        tool_uses = [b for b in response.content if b.type == "tool_use"]
        emit(
            "model_done",
            {
                "round": round_ + 1,
                "seconds": time.perf_counter() - t,
                "updates": updates,
                "fallbacks": fallbacks,
                "stop_reason": response.stop_reason,
                "n_tool_calls": len(tool_uses),
            },
        )

        if response.stop_reason != "tool_use":
            break

        tool_results = []
        for block in tool_uses:
            emit("tool_start", {"name": block.name, "input": dict(block.input)})
            t = time.perf_counter()
            output, is_error = run_tool(block.name, block.input)
            call = ToolCall(
                block.name, dict(block.input), output, is_error, time.perf_counter() - t
            )
            result.tool_calls.append(call)
            emit("tool_done", asdict(call))
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": output,
                    "is_error": is_error,
                }
            )
        # All results for one assistant turn go back in a single user message.
        messages.append({"role": "user", "content": tool_results})

    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if response.stop_reason == "refusal":
        text = text or "(The model declined to answer this question.)"
    elif response.stop_reason == "max_tokens":
        text += "\n(Answer cut off: max_tokens reached.)"
    result.answer = text
    result.seconds = time.perf_counter() - t0
    return result


# ---------------------------------------------------------------- CLI

DEMO_QUESTIONS = [
    ("no search needed", "What is the capital of Australia?"),
    ("freshness", "Who is the current Secretary-General of the United Nations?"),
    ("disambiguation", "What's Mercury's orbital period?"),
    (
        "multi-hop",
        "Who directed the film that won Best Picture at the most recent Academy "
        "Awards, and in which city were they born?",
    ),
    (
        "abstention",
        "What did Marie Curie eat for breakfast on the day she won her first Nobel Prize?",
    ),
]


def main() -> None:
    p = argparse.ArgumentParser(description="Ask questions answered with Claude + Wikipedia.")
    p.add_argument("question", nargs="*", help="question to ask (omit for interactive mode)")
    p.add_argument("--demo", action="store_true", help="run the sample questions")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument(
        "--effort", default=DEFAULT_EFFORT, choices=["low", "medium", "high", "xhigh", "max"]
    )
    p.add_argument("-v", "--verbose", action="store_true", help="show tool outputs")
    args = p.parse_args()

    client = anthropic.Anthropic()
    trace = LiveTrace(verbose=args.verbose)

    def ask(q: str, label: str | None = None) -> None:
        trace.header(q, label)
        trace.result(
            run_agent(q, model=args.model, effort=args.effort, client=client, on_event=trace)
        )

    if args.demo:
        for label, q in DEMO_QUESTIONS:
            ask(q, label)
    elif args.question:
        ask(" ".join(args.question))
    else:
        console.print(
            "[bold]Ask a question about anything on Wikipedia[/] [dim](Ctrl-D to quit)[/]"
        )
        while True:
            try:
                q = input("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if q:
                ask(q)


if __name__ == "__main__":
    main()
