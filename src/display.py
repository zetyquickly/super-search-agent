"""Live terminal rendering of an agent run: model steps, tool calls, answer."""

from __future__ import annotations

import re

from rich.console import Console, Group
from rich.markdown import Markdown
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console(highlight=False)

ICON = {"search_wikipedia": "🔎", "read_pages": "📄"}


def _plural(n: int, word: str, plural: str | None = None) -> str:
    return f"{n} {word if n == 1 else plural or word + 's'}"


def _row(gutter: str, content: str) -> Table:
    """One trace line; wrapped continuation lines stay indented past the gutter."""
    grid = Table.grid(padding=0)
    grid.add_column(width=Text.from_markup(gutter).cell_len, no_wrap=True)
    grid.add_column(ratio=1)
    grid.add_row(Text.from_markup(gutter), Text.from_markup(content))
    return grid


def _tool_arg(name: str, inp: dict) -> str:
    if name == "search_wikipedia":
        return escape(f'"{inp.get("query", "")}"')
    focus = f' [dim]focus="{escape(inp["focus"])}"[/]' if inp.get("focus") else ""
    return escape(", ".join(inp.get("titles", []))) + focus


def _tool_summary(name: str, output: str, is_error: bool) -> str:
    if is_error:
        return f"[red]✗ {escape(output.splitlines()[0])}[/]"
    if name == "search_wikipedia":
        titles = re.findall(r"^\[\d+\] (.+)$", output, flags=re.M)
        return "→ " + escape(" · ".join(titles) if titles else output.splitlines()[0])
    if name == "read_pages":
        parts = []
        for m in re.finditer(r'^<page title="(.*?)"(.*?)>$', output, flags=re.M):
            title, attrs = escape(m.group(1)), m.group(2)
            if 'missing="true"' in attrs:
                parts.append(f"[red]{title} (not found)[/]")
            else:
                chars = int(re.search(r'chars="(\d+)"', attrs).group(1))
                trunc = ", truncated" if 'truncated="true"' in attrs else ""
                parts.append(f"{title} ({chars:,} chars{trunc})")
        return "→ " + " · ".join(parts)
    return "→ " + escape(output[:80])


class LiveTrace:
    """Event sink for run_agent(on_event=...): prints each step as it happens."""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self._status = None

    def header(self, question: str, label: str | None = None) -> None:
        console.print()
        console.print(
            Panel(
                Text(question, style="bold"),
                title=f"[bold]{escape(label)}[/]" if label else None,
                title_align="left",
                border_style="cyan",
                padding=(0, 1),
            )
        )

    def __call__(self, event: str, data: dict) -> None:
        getattr(self, "_on_" + event)(**data)

    def _spin(self, msg: str) -> None:
        self._status = console.status(f"[dim]{msg}[/]", spinner="dots")
        self._status.start()

    # -- events emitted by run_agent ------------------------------------------------

    def _on_model_start(self, round: int, model: str, tools_allowed: bool) -> None:
        note = "" if tools_allowed else " · tool limit reached, answering"
        self._spin(f"step {round} · {model} thinking…{note}")

    def _on_model_done(
        self,
        round: int,
        seconds: float,
        updates: list[str],
        fallbacks: list[str],
        stop_reason: str,
        n_tool_calls: int,
    ) -> None:
        self._status.stop()
        what = _plural(n_tool_calls, "tool call") if n_tool_calls else stop_reason
        console.print(f"[bold magenta]●[/] [bold]step {round}[/] [dim]· {seconds:.1f}s · {what}[/]")
        for f in fallbacks:
            console.print(_row("[dim]│[/]  ", f"[yellow]↪ {escape(f)}[/]"))
        for u in updates:
            console.print(_row("[dim]│[/]  💭 ", f"[italic dim]{escape(u)}[/]"))

    def _on_tool_start(self, name: str, input: dict) -> None:
        self._spin(f"{ICON.get(name, '🔧')} {name} {_tool_arg(name, input)}")

    def _on_tool_done(
        self, name: str, input: dict, output: str, is_error: bool, seconds: float
    ) -> None:
        self._status.stop()
        console.print(
            _row(
                f"[dim]├─[/] {ICON.get(name, '🔧')} ",
                f"[bold cyan]{name}[/] {_tool_arg(name, input)} [dim]{seconds:.1f}s[/]",
            )
        )
        console.print(_row("[dim]│[/]     ", f"[dim]{_tool_summary(name, output, is_error)}[/]"))
        if self.verbose:
            excerpt = output[:600] + ("…" if len(output) > 600 else "")
            console.print(_row("[dim]│[/]     ", f"[dim]{escape(excerpt)}[/]"))

    # -- final summary ----------------------------------------------------------------

    def result(self, r) -> None:
        n_search = sum(c.name == "search_wikipedia" for c in r.tool_calls)
        n_read = sum(c.name == "read_pages" for c in r.tool_calls)
        console.print(
            "[dim]╰─[/] [bold red]✗ refused[/]"
            if r.stop_reason == "refusal"
            else "[dim]╰─[/] [bold green]✓ answer[/]"
        )
        used = (
            f"[green]search used: yes[/] [dim]({_plural(n_search, 'search', 'searches')}, "
            f"{_plural(n_read, 'page read')})[/]"
            if r.searched
            else "[yellow]search used: no[/] [dim](answered from model knowledge)[/]"
        )
        stats = Text.from_markup(
            f"{used}\n[dim]{r.model} · {_plural(r.model_calls, 'model call')} · {r.seconds:.1f}s · "
            f"{r.input_tokens + r.cache_write_tokens + r.cache_read_tokens:,} in ({r.cache_read_tokens:,} cached) / {r.output_tokens:,} out tokens · ${r.cost_usd:.3f} · stop={r.stop_reason}[/]"
        )
        console.print(
            Panel(
                Group(Markdown(r.answer or "_(empty answer)_"), Text(), stats),
                title="[bold]Answer[/]",
                title_align="left",
                border_style="green" if r.stop_reason == "end_turn" else "yellow",
                padding=(0, 1),
            )
        )
