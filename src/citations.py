"""Deterministic citation verification against live Wikipedia.

Answers end with a block like:
    Sources:
    - [Article Title] "verbatim quote from the article"

For each quote we fetch the cited article ourselves (independently of the agent's tool calls)
and check that the quote occurs in it word for word. Matching is on normalized word sequences:
case, accents, punctuation and table separators are ignored; the words and their order are not.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from tools import _fetch_article, _get

SOURCE_LINE = re.compile(r'^\s*[-*•]?\s*\[([^\[\]]+)\]\s*[:–—-]?\s*["“](.+?)["”]\s*$', re.M)
MIN_QUOTE_WORDS = 3  # shorter fragments ("Paris") prove nothing; infobox lines like "Attendance: 80,663" pass


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"\[\d+\]|\[[a-z]\]", " ", text.casefold())   # footnote markers
    return " ".join(re.findall(r"[a-z0-9]+", text))


def parse_sources(answer: str) -> list[tuple[str, str]]:
    """[(title, quote)] from the answer's Sources block (or anywhere, if no header)."""
    m = re.search(r"^\s*\**Sources\**\s*:?\s*\**\s*$|^\s*\**Sources\**\s*:", answer, re.M | re.I)
    block = answer[m.start():] if m else answer
    return [(t.strip(), q.strip()) for t, q in SOURCE_LINE.findall(block)]


@lru_cache(maxsize=256)
def article_cells(title: str) -> frozenset[str]:
    """Normalized complete lines and table cells of the rendered article."""
    art = _fetch_article(title)
    if art is None:
        return frozenset()
    return frozenset(n for piece in re.split(r"\n|\|", art.full_text) if (n := norm(piece)))


@lru_cache(maxsize=256)
def article_text(title: str) -> str | None:
    """Normalized text of the live article: rendered HTML (incl. tables/infobox) + plain extract."""
    parts = []
    art = _fetch_article(title)
    if art is not None:
        parts.append(art.full_text)
    pages = _get({"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1,
                  "titles": title})["query"]["pages"]
    if pages and pages[0].get("extract"):
        parts.append(pages[0]["extract"])
    return norm("\n".join(parts)) if parts else None


def quote_in_article(quote: str, text: str) -> bool:
    # An elided quote ("A … B") is valid if every fragment of MIN_QUOTE_WORDS+ words is present.
    frags = [norm(f) for f in re.split(r"\.\.\.|…|\[\.\.\.\]", quote)]
    frags = [f for f in frags if len(f.split()) >= MIN_QUOTE_WORDS]
    return bool(frags) and all(f" {f} " in f" {text} " for f in frags)


def gold_in(text_norm: str, gold_answers: list[str]) -> bool:
    for g in gold_answers:
        g = re.sub(r"\(.*?\)", " ", g)                     # "1975 (film)" -> "1975"
        parts = [norm(p) for p in re.split(r"\band\b|,(?=\s*[A-Z])", g)] if " and " in g else [norm(g)]
        parts = [p for p in parts if p]
        if parts and all(f" {p} " in f" {text_norm} " for p in parts):
            return True
    return False


def verify(answer: str, gold_answers: list[str] | None = None) -> dict:
    sources = parse_sources(answer)
    checked = []
    for title, quote in sources:
        text = article_text(title)
        # Short quotes count only when they are an entire table cell or line ("Kensō Soai").
        too_short = (len(norm(quote).split()) < MIN_QUOTE_WORDS
                     and norm(quote) not in (article_cells(title) if text else frozenset()))
        valid = bool(text) and not too_short and (quote_in_article(quote, text)
                                                  or norm(quote) in article_cells(title))
        checked.append({"title": title, "quote": quote, "article_found": text is not None,
                        "too_short": too_short, "valid": valid,
                        "has_gold": bool(gold_answers) and gold_in(norm(quote), gold_answers)})
    valid = [c for c in checked if c["valid"]]
    return {
        "n_quotes": len(checked),
        "n_valid": len(valid),
        "quote_validity": len(valid) / len(checked) if checked else None,
        # the gold answer appears in the verified quotes (parts of "A and B" may come from different quotes)
        # A short whole-cell quote ("Kensō Soai") can complete the evidence but never carry it alone.
        "supported": (any(len(norm(c["quote"]).split()) >= MIN_QUOTE_WORDS for c in valid)
                      and gold_in(" ".join(norm(c["quote"]) for c in valid), gold_answers))
                     if gold_answers else None,
        "quotes": checked,
    }
