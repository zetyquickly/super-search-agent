"""Wikipedia retrieval via the live MediaWiki API, exposed to Claude as tools."""

from __future__ import annotations

import html
import math
import os
import time
import threading
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path

import httpx
from dotenv import load_dotenv
from pydantic import Field, ValidationError

from schemas import StrictModel, strict_json_schema

load_dotenv(Path(__file__).parent.parent / ".env")

API_URL = "https://en.wikipedia.org/w/api.php"
# Wikimedia's User-Agent policy (https://meta.wikimedia.org/wiki/User-Agent_policy) requires
# automated clients to identify themselves with contact info, e.g.
#   WIKIPEDIA_USER_AGENT="media-wiki-qa/0.1 (https://github.com/<you>/<repo>; you@example.com)"
# Requests without it are refused with 403.
USER_AGENT = os.environ.get(
    "WIKIPEDIA_USER_AGENT",
    "super-search-agent/0.1 (https://github.com/zetyquickly/super-search-agent)",
)
HEADERS = {"User-Agent": f"{USER_AGENT} httpx/{httpx.__version__}"}

SEARCH_LIMIT = 5  # results returned per search
INTRO_CHARS = 600  # lead-section excerpt per search result
PAGE_CHARS = 20_000  # budget per page in read_pages (~5k tokens)
MAX_PAGES_PER_READ = 3

_client = httpx.Client(headers=HEADERS, timeout=20.0)


class WikipediaBlocked(RuntimeError):
    pass


# Wikimedia etiquette: few requests in flight, back off when told to (429/503 + Retry-After).
_inflight = threading.BoundedSemaphore(2)
MAX_RETRIES = 4


def _get(params: dict) -> dict:
    for attempt in range(MAX_RETRIES + 1):
        with _inflight:
            r = _client.get(API_URL, params={"format": "json", "formatversion": 2, **params})
        if r.status_code == 403:
            raise WikipediaBlocked(
                "Wikipedia refused the request (403, robot policy). Set WIKIPEDIA_USER_AGENT in "
                ".env to a User-Agent with contact info (see tools.py)."
            )
        if r.status_code in (429, 503) and attempt < MAX_RETRIES:
            retry_after = r.headers.get("Retry-After", "")
            time.sleep(float(retry_after) if retry_after.isdigit() else 2 * 2**attempt)
            continue
        r.raise_for_status()
        return r.json()
    raise AssertionError("unreachable")


def _clean_snippet(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s))


def _url(title: str) -> str:
    return "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")


def search_wikipedia(query: str) -> str:
    """Full-text search; returns top titles with a match snippet and the article's lead excerpt."""
    hits = _get(
        {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srlimit": SEARCH_LIMIT,
            "srprop": "snippet",
        }
    )["query"]["search"]
    if not hits:
        return f"No Wikipedia results for {query!r}. Try different keywords (entity names, not full questions)."

    titles = [h["title"] for h in hits]
    pages = _get(
        {
            "action": "query",
            "prop": "extracts",
            "exintro": 1,
            "explaintext": 1,
            "exlimit": "max",
            "titles": "|".join(titles),
        }
    )["query"]["pages"]
    intros = {p["title"]: (p.get("extract") or "").strip() for p in pages}

    out = []
    for i, h in enumerate(hits, 1):
        intro = intros.get(h["title"], "")
        if len(intro) > INTRO_CHARS:
            intro = intro[:INTRO_CHARS].rsplit(" ", 1)[0] + " …"
        out.append(
            f"[{i}] {h['title']}\n"
            f"    match: {_clean_snippet(h['snippet'])}\n"
            f"    intro: {intro or '(no intro)'}"
        )
    return "\n\n".join(out)


# ------------------------------------------------------------------ article rendering
# Articles come from action=parse (rendered HTML) instead of the plain-text extracts API,
# because extracts drop infoboxes and tables (e.g. aircraft specifications, team rosters).

LEAD_CHARS = 4_000  # cap for lead section incl. infobox when a page is too long
TOC_CHARS = 1_500
CHUNK_CHARS = 1_200  # body is split into chunks of about this size for focus ranking
SKIP_SECTIONS = {
    "references",
    "notes",
    "external links",
    "further reading",
    "bibliography",
    "sources",
    "citations",
    "footnotes",
    "explanatory notes",
    "works cited",
}
_SKIP_CLASSES = (
    "mw-editsection",
    "navbox",
    "reflist",
    "mw-references-wrap",
    "references",
    "metadata",
    "noprint",
    "sistersitebox",
    "mw-empty-elt",
    "shortdescription",
    "sortkey",
    "mw-cite-backlink",
    "ambox",
    "mbox",
    "printfooter",
    "catlinks",
)
_VOID = {"br", "img", "hr", "wbr", "meta", "link", "input", "col", "source", "area", "base"}
_BLOCK_TAGS = {"p", "li", "dd", "dt", "figcaption", "blockquote", "div", "ul", "ol", "dl"}


class _HtmlToBlocks(HTMLParser):
    """Turns MediaWiki article HTML into blocks: ("h", level, text), ("p", text),
    ("table", is_infobox, caption, rows[[cells]])."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple] = []
        self.stack: list[str] = []
        self.skip_at: int | None = None  # stack depth where a skipped element began
        self.buf: list[str] = []  # current paragraph text
        self.head: list[str] | None = None  # current heading text
        self.head_level = 0
        self.tables: list[dict] = []  # open tables (nested tables are flattened)
        self.cell: list[str] | None = None

    def _skip(self, tag: str, attrs: dict) -> bool:
        cls = attrs.get("class") or ""
        if tag in ("style", "script") or "display:none" in (attrs.get("style") or "").replace(
            " ", ""
        ):
            return True
        if tag == "sup" and "reference" in cls:
            return True
        return any(c in cls.split() or c in cls for c in _SKIP_CLASSES)

    def _flush_para(self) -> None:
        text = " ".join("".join(self.buf).split())
        self.buf = []
        if text:
            self.blocks.append(("p", text))

    def handle_starttag(self, tag, attrs_list):
        attrs = dict(attrs_list)
        if self.skip_at is not None:
            if tag not in _VOID:
                self.stack.append(tag)
            return
        if self._skip(tag, attrs):
            if tag not in _VOID:
                self.skip_at = len(self.stack)
                self.stack.append(tag)
            return
        if tag not in _VOID:
            self.stack.append(tag)
        if tag in ("h2", "h3", "h4", "h5"):
            self._flush_para()
            self.head, self.head_level = [], int(tag[1])
        elif tag == "table":
            if self.tables:  # nested: keep collecting into the outer cell
                return
            self._flush_para()
            self.tables.append(
                {
                    "infobox": "infobox" in (attrs.get("class") or ""),
                    "caption": [],
                    "rows": [],
                    "in_caption": False,
                }
            )
        elif self.tables and len(self.tables) == 1:
            t = self.tables[0]
            if tag == "tr":
                t["rows"].append([])
            elif tag in ("td", "th"):
                self.cell = []
            elif tag == "caption":
                t["in_caption"] = True
        elif tag == "br":
            self._text(" ")
        elif tag in _BLOCK_TAGS:
            self._flush_para()

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        # pop to the matching open tag (tolerates sloppy HTML)
        if tag in self.stack:
            while self.stack:
                top = self.stack.pop()
                if self.skip_at is not None and len(self.stack) == self.skip_at:
                    self.skip_at = None
                    return
                if top == tag:
                    break
        if self.skip_at is not None:
            return
        if tag in ("h2", "h3", "h4", "h5") and self.head is not None:
            text = " ".join("".join(self.head).split())
            self.head = None
            if text:
                self.blocks.append(("h", self.head_level, text))
        elif self.tables and tag in ("td", "th") and self.cell is not None:
            if self.tables[0]["rows"]:
                self.tables[0]["rows"][-1].append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif self.tables and tag == "caption":
            self.tables[0]["in_caption"] = False
        elif tag == "table" and self.tables and "table" not in self.stack:
            t = self.tables.pop()
            rows = [r for r in t["rows"] if any(c for c in r)]
            if rows:
                self.blocks.append(
                    ("table", t["infobox"], " ".join("".join(t["caption"]).split()), rows)
                )
        elif tag in _BLOCK_TAGS and not self.tables:
            self._flush_para()

    def _text(self, data: str) -> None:
        if self.head is not None:
            self.head.append(data)
        elif self.tables:
            t = self.tables[0]
            if t["in_caption"]:
                t["caption"].append(data)
            elif self.cell is not None:
                self.cell.append(data)
        else:
            self.buf.append(data)

    def handle_data(self, data):
        if self.skip_at is None:
            self._text(data)

    def close(self):
        super().close()
        self._flush_para()


def _render_table(is_infobox: bool, caption: str, rows: list[list[str]]) -> list[str]:
    """Infobox -> 'key: value' lines; other tables -> 'a | b | c' rows (header first)."""
    if is_infobox:
        lines = ["[Infobox]"]
        for r in rows:
            cells = [c for c in r if c]
            if len(cells) >= 2:
                lines.append(f"{cells[0]}: {' ; '.join(cells[1:])}")
            elif cells:
                lines.append(f"-- {cells[0]} --")
        return lines
    lines = [f"[Table{': ' + caption if caption else ''}]"]
    lines += [" | ".join(r) for r in rows]
    return lines


@dataclass
class _Chunk:
    section: str  # "Section > Subsection"
    text: str
    order: int


@dataclass
class _Article:
    title: str
    lead: str
    chunks: list[_Chunk]
    toc: list[tuple[int, str, int]]  # (level, heading, chars)

    @property
    def full_text(self) -> str:
        parts, last = [self.lead], None
        for c in self.chunks:
            if c.section != last:
                parts.append(f"\n== {c.section} ==")
                last = c.section
            parts.append(c.text)
        return "\n".join(parts).strip()


def _split_rows(header: str | None, lines: list[str]) -> list[str]:
    """Group table rows into chunks of ~CHUNK_CHARS, repeating the header row."""
    out, cur = [], []
    for ln in lines:
        if cur and sum(len(x) + 1 for x in cur) + len(ln) > CHUNK_CHARS:
            out.append("\n".join(cur))
            cur = [header] if header else []
        cur.append(ln)
    if cur:
        out.append("\n".join(cur))
    return out


@lru_cache(maxsize=64)
def _fetch_article(title: str) -> _Article | None:
    data = _get(
        {
            "action": "parse",
            "page": title,
            "prop": "text",
            "redirects": 1,
            "disableeditsection": 1,
            "disabletoc": 1,
            "disablelimitreport": 1,
        }
    )
    if "error" in data:
        return None
    parser = _HtmlToBlocks()
    parser.feed(data["parse"]["text"])
    parser.close()

    lead_lines: list[str] = []
    chunks: list[_Chunk] = []
    toc: list[tuple[int, str, int]] = []
    path: list[tuple[int, str]] = []
    skipping = False
    for b in parser.blocks:
        if b[0] == "h":
            _, level, text = b
            path = [p for p in path if p[0] < level] + [(level, text)]
            skipping = path[0][1].casefold() in SKIP_SECTIONS
            if not skipping:
                toc.append((level, text, 0))
            continue
        if skipping:
            continue
        lines = _render_table(*b[1:]) if b[0] == "table" else [b[1]]
        if not path:
            lead_lines += lines
            continue
        section = " > ".join(t for _, t in path)
        if b[0] == "table" and sum(len(x) for x in lines) > CHUNK_CHARS:
            header = lines[1] if len(lines) > 1 else None
            texts = (
                _split_rows(lines[0] + ("\n" + header if header else ""), lines[2:])
                if header
                else _split_rows(None, lines)
            )
        else:
            texts = ["\n".join(lines)]
        for t in texts:
            chunks.append(_Chunk(section, t, len(chunks)))
            lvl, head, n = toc[-1]
            toc[-1] = (lvl, head, n + len(t))
    return _Article(data["parse"]["title"], "\n".join(lead_lines), chunks, toc)


_STOP = set(
    "a an and are as at be by for from has have in is it its of on or that the this to "
    "was were what when where which who whom why how with did does do".split()
)


def _terms(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.casefold())
    out = []
    for w in re.findall(r"[a-z0-9]+", text):
        if w in _STOP:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[: -len(suf)]
                break
        out.append(w)
    return out


def _rank(chunks: list[_Chunk], focus: str) -> list[tuple[float, _Chunk]]:
    """BM25 over chunks (section headings count as chunk text)."""
    q = set(_terms(focus))
    docs = [_terms(c.section + " " + c.text) for c in chunks]
    if not q or not docs:
        return []
    n, avg = len(docs), sum(map(len, docs)) / len(docs)
    df = {t: sum(t in set(d) for d in docs) for t in q}
    scored = []
    for c, d in zip(chunks, docs):
        tf = {t: d.count(t) for t in q}
        s = sum(
            math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            * tf[t]
            * 2.2
            / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / avg))
            for t in q
            if tf[t]
        )
        if s > 0:
            scored.append((s, c))
    return sorted(scored, key=lambda x: -x[0])


def _render_article(a: _Article, focus: str | None) -> tuple[str, bool]:
    """Returns (text, complete). Whole article if it fits, else lead + TOC + selected chunks."""
    full = a.full_text
    if len(full) <= PAGE_CHARS:
        return full, True

    lead = a.lead if len(a.lead) <= LEAD_CHARS else a.lead[:LEAD_CHARS] + " […]"
    toc = "Sections (chars): " + "; ".join(
        f"{'  ' * (lvl - 2)}{h} ({n:,})" for lvl, h, n in a.toc if n or lvl == 2
    )
    toc = toc if len(toc) <= TOC_CHARS else toc[:TOC_CHARS] + " […]"
    budget = PAGE_CHARS - len(lead) - len(toc)

    if focus:
        ranked = _rank(a.chunks, focus)
        picked, used = [], 0
        for _, c in ranked:
            if used + len(c.text) > budget:
                continue
            picked.append(c)
            used += len(c.text)
        mode = f'Showing the sections that best match focus "{focus}"'
        if not picked:
            mode = f'No section matched focus "{focus}"; showing the beginning instead'
    if not focus or not picked:
        picked, used = [], 0
        for c in a.chunks:
            if used + len(c.text) > budget:
                break
            picked.append(c)
            used += len(c.text)
        mode = (
            mode
            if focus
            else (
                "Showing the beginning of the article. Call read_pages again "
                "with `focus` keywords to get other sections"
            )
        )

    picked.sort(key=lambda c: c.order)
    body, last_order, last_section = [], -1, None
    for c in picked:
        if c.order != last_order + 1:
            skipped = sum(len(x.text) for x in a.chunks[last_order + 1 : c.order])
            body.append(f"[… {skipped:,} chars skipped …]")
        if c.section != last_section:
            body.append(f"== {c.section} ==")
            last_section = c.section
        body.append(c.text)
        last_order = c.order
    rest = sum(len(x.text) for x in a.chunks[last_order + 1 :])
    if rest:
        body.append(f"[… {rest:,} chars skipped …]")
    text = f"{lead}\n\n{toc}\n\n[{mode}; {len(full):,} chars in total.]\n\n" + "\n".join(body)
    return text, False


def read_pages(titles: list[str], focus: str | None = None) -> str:
    """Return up to MAX_PAGES_PER_READ articles (lead, infobox, tables; long ones focus-selected)."""
    out = []
    for title in titles[:MAX_PAGES_PER_READ]:
        a = _fetch_article(title.strip())
        if a is None:
            out.append(
                f'<page title="{title}" missing="true">\nPage not found; use an exact '
                f"title from search results.\n</page>"
            )
            continue
        text, complete = _render_article(a, (focus or "").strip() or None)
        attrs = f'title="{a.title}" url="{_url(a.title)}" chars="{len(a.full_text)}"'
        if not complete:
            attrs += ' truncated="true"'
        out.append(f"<page {attrs}>\n{text}\n</page>")
    if len(titles) > MAX_PAGES_PER_READ:
        out.append(f"(only the first {MAX_PAGES_PER_READ} titles were read)")
    return "\n\n".join(out)


class SearchWikipediaInput(StrictModel):
    query: str = Field(description="Keywords or an article title.")


class ReadPagesInput(StrictModel):
    titles: list[str] = Field(description="Exact article titles.")
    focus: str | None = Field(
        None,
        description="Keywords describing the information you are looking for; used to pick "
        "sections of long articles.",
    )


TOOLS = [
    {
        "name": "search_wikipedia",
        "description": (
            "Keyword search over English Wikipedia (live). Returns up to 5 articles, each with "
            "its title, a snippet showing where the query matched, and the opening of the "
            "article's lead section. This is a keyword search engine, not a question answerer: "
            "queries work best as entity names or short keyword phrases (e.g. 'Mercury planet "
            "orbit', '1921 Nobel Prize in Physics'), not full sentences. Use read_pages to get "
            "an article's full text when the lead excerpt is not enough."
        ),
        "input_schema": strict_json_schema(SearchWikipediaInput),
        "strict": True,
    },
    {
        "name": "read_pages",
        "description": (
            f"Read up to {MAX_PAGES_PER_READ} Wikipedia articles by exact title (as returned by "
            "search_wikipedia). The text includes the infobox (as 'key: value' lines) and tables "
            "(as 'a | b | c' rows). Articles up to about 20,000 characters are returned whole. "
            "For longer articles you get the lead section, the infobox, a table of contents with "
            "section sizes, and the body sections that best match `focus` (or the beginning of the "
            "body if no focus is given); skipped parts are marked. Pass `focus` with the specific "
            "keywords you need (e.g. 'lifts east west legs contract', 'roster jersey number'); if "
            "the answer is not in the returned parts, call again with different focus keywords."
        ),
        "input_schema": strict_json_schema(ReadPagesInput),
        "strict": True,
    },
]

HANDLERS = {
    "search_wikipedia": (SearchWikipediaInput, lambda a: search_wikipedia(a.query)),
    "read_pages": (ReadPagesInput, lambda a: read_pages(a.titles, a.focus)),
}


def run_tool(name: str, tool_input: dict) -> tuple[str, bool]:
    """Validate the model's input and execute a tool; returns (content, is_error)."""
    if name not in HANDLERS:
        return f"Unknown tool: {name}", True
    input_model, handler = HANDLERS[name]
    try:
        args = input_model.model_validate(tool_input)
    except ValidationError as e:
        return f"Invalid input for {name}: {e}", True
    try:
        return handler(args), False
    except WikipediaBlocked as e:
        return str(e), True
    except httpx.HTTPError as e:
        return f"Wikipedia API error: {e}", True
