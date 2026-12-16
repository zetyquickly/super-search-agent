"""Wikipedia retrieval via the live MediaWiki API, exposed to Claude as tools."""

from __future__ import annotations

import html
import os
import re
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

API_URL = "https://en.wikipedia.org/w/api.php"
# Wikimedia's User-Agent policy (https://meta.wikimedia.org/wiki/User-Agent_policy) requires
# automated clients to identify themselves with contact info, e.g.
#   WIKIPEDIA_USER_AGENT="media-wiki-qa/0.1 (https://github.com/<you>/<repo>; you@example.com)"
# Requests without it are refused with 403.
USER_AGENT = os.environ.get(
    "WIKIPEDIA_USER_AGENT",
    "super-search-agent/0.1 (https://github.com/zetyquickly/super-search-agent)")
HEADERS = {"User-Agent": f"{USER_AGENT} httpx/{httpx.__version__}"}

SEARCH_LIMIT = 5          # results returned per search
INTRO_CHARS = 600         # lead-section excerpt per search result
PAGE_CHARS = 20_000       # cap per page in read_pages (~5k tokens)
MAX_PAGES_PER_READ = 3

_client = httpx.Client(headers=HEADERS, timeout=20.0)


class WikipediaBlocked(RuntimeError):
    pass


def _get(params: dict) -> dict:
    r = _client.get(API_URL, params={"format": "json", "formatversion": 2, **params})
    if r.status_code == 403:
        raise WikipediaBlocked(
            "Wikipedia refused the request (403, robot policy). Set WIKIPEDIA_USER_AGENT in "
            ".env to a User-Agent with contact info (see tools.py).")
    r.raise_for_status()
    return r.json()


def _clean_snippet(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s))


def _url(title: str) -> str:
    return "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")


def search_wikipedia(query: str) -> str:
    """Full-text search; returns top titles with a match snippet and the article's lead excerpt."""
    hits = _get({"action": "query", "list": "search", "srsearch": query,
                 "srlimit": SEARCH_LIMIT, "srprop": "snippet"})["query"]["search"]
    if not hits:
        return f"No Wikipedia results for {query!r}. Try different keywords (entity names, not full questions)."

    titles = [h["title"] for h in hits]
    pages = _get({"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
                  "exlimit": "max", "titles": "|".join(titles)})["query"]["pages"]
    intros = {p["title"]: (p.get("extract") or "").strip() for p in pages}

    out = []
    for i, h in enumerate(hits, 1):
        intro = intros.get(h["title"], "")
        if len(intro) > INTRO_CHARS:
            intro = intro[:INTRO_CHARS].rsplit(" ", 1)[0] + " …"
        out.append(f"[{i}] {h['title']}\n"
                   f"    match: {_clean_snippet(h['snippet'])}\n"
                   f"    intro: {intro or '(no intro)'}")
    return "\n\n".join(out)


def read_pages(titles: list[str]) -> str:
    """Return the plain-text content of up to MAX_PAGES_PER_READ articles (truncated)."""
    out = []
    for title in titles[:MAX_PAGES_PER_READ]:
        # Full-text extracts are limited to one page per request.
        pages = _get({"action": "query", "prop": "extracts", "explaintext": 1,
                      "redirects": 1, "titles": title})["query"]["pages"]
        p = pages[0]
        if p.get("missing") or not p.get("extract"):
            out.append(f'<page title="{title}" missing="true">\nPage not found; use an exact '
                       f'title from search results.\n</page>')
            continue
        # Wrap in tags: the extract itself uses "== Section ==" headings.
        text, full_len = p["extract"], len(p["extract"])
        truncated = full_len > PAGE_CHARS
        if truncated:
            text = text[:PAGE_CHARS] + f"\n[… truncated at {PAGE_CHARS:,} of {full_len:,} chars]"
        attrs = f'title="{p["title"]}" url="{_url(p["title"])}" chars="{full_len}"'
        if truncated:
            attrs += ' truncated="true"'
        out.append(f"<page {attrs}>\n{text}\n</page>")
    if len(titles) > MAX_PAGES_PER_READ:
        out.append(f"(only the first {MAX_PAGES_PER_READ} titles were read)")
    return "\n\n".join(out)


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
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keywords or an article title."}
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "read_pages",
        "description": (
            f"Fetch the full plain text of up to {MAX_PAGES_PER_READ} Wikipedia articles by exact "
            f"title (as returned by search_wikipedia). Long articles are truncated to the first "
            f"{PAGE_CHARS} characters. Use this when the answer requires details beyond the "
            "search result excerpts."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "titles": {"type": "array", "items": {"type": "string"},
                           "description": "Exact article titles."}
            },
            "required": ["titles"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]

HANDLERS = {
    "search_wikipedia": lambda inp: search_wikipedia(inp["query"]),
    "read_pages": lambda inp: read_pages(inp["titles"]),
}


def run_tool(name: str, tool_input: dict) -> tuple[str, bool]:
    """Execute a tool; returns (content, is_error)."""
    try:
        return HANDLERS[name](tool_input), False
    except KeyError:
        return f"Unknown tool: {name}", True
    except WikipediaBlocked as e:
        return str(e), True
    except httpx.HTTPError as e:
        return f"Wikipedia API error: {e}", True
