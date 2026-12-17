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
MIN_QUOTE_WORDS = (
    3  # shorter fragments ("Paris") prove nothing; infobox lines like "Attendance: 80,663" pass
)


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"\[\d+\]|\[[a-z]\]", " ", text.casefold())  # footnote markers
    return " ".join(re.findall(r"[a-z0-9]+", text))


def parse_sources(answer: str) -> list[tuple[str, str]]:
    """[(title, quote)] from the answer's Sources block (or anywhere, if no header)."""
    m = re.search(r"^\s*\**Sources\**\s*:?\s*\**\s*$|^\s*\**Sources\**\s*:", answer, re.M | re.I)
    block = answer[m.start() :] if m else answer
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
    pages = _get(
        {"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": title}
    )["query"]["pages"]
    if pages and pages[0].get("extract"):
        parts.append(pages[0]["extract"])
    return norm("\n".join(parts)) if parts else None


def quote_in_article(quote: str, text: str) -> bool:
    # An elided quote ("A … B") is valid if every fragment of MIN_QUOTE_WORDS+ words is present.
    frags = [norm(f) for f in re.split(r"\.\.\.|…|\[\.\.\.\]", quote)]
    frags = [f for f in frags if len(f.split()) >= MIN_QUOTE_WORDS]
    return bool(frags) and all(f" {f} " in f" {text} " for f in frags)


STOPWORDS = {"of", "the", "a", "an", "in", "on", "at", "to", "and", "by", "is", "was"}


def _tokens(text_norm: str) -> set[str]:
    return set(re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", r"\1", text_norm).split())  # 2976th -> 2976


def _gold_parts(gold: str) -> list[tuple[str, bool]]:
    """Split a gold answer into parts that must all be present: ("John Bevis, 1737") -> two parts.
    Each part is (normalized text, looks_like_a_person_name)."""
    gold = re.sub(r"\(.*?\)", " ", gold)  # "1975 (film)" -> "1975"
    out = []
    for raw in re.split(r"\band\b|[,;]", gold):
        words = raw.split()
        name_like = (
            2 <= len(words) <= 4
            and all(w[:1].isupper() for w in words)
            and not any(ch.isdigit() for ch in raw)
        )
        if n := norm(raw):
            out.append((n, name_like))
    return out


def gold_match(
    text_norm: str, gold_answers: list[str], lenient: bool = False, question: str = ""
) -> str | None:
    """How a gold answer occurs in text: "exact" phrase, or (lenient) "tokens" = every content word
    of every part present (dates/ordinals in any format), or "surname" = a person name matched by
    its last word. None if no gold answer matches."""
    padded = f" {text_norm} "
    for g in gold_answers:
        g_ = re.sub(r"\(.*?\)", " ", g)
        parts = (
            [norm(x) for x in re.split(r"\band\b|,(?=\s*[A-Z])", g_)]
            if " and " in g_
            else [norm(g_)]
        )
        parts = [x for x in parts if x]
        if parts and all(f" {x} " in padded for x in parts):
            return "exact"
    if not lenient:
        return None
    toks = _tokens(text_norm)
    q_toks = _tokens(norm(question))  # a surname already in the question proves nothing
    for g in gold_answers:
        parts, used_surname = _gold_parts(g), False
        ok = bool(parts)
        for text, name_like in parts:
            content = [t for t in _tokens(text) if t not in STOPWORDS]
            if content and all(t in toks for t in content):
                continue
            if name_like and text.split()[-1] in toks and text.split()[-1] not in q_toks:
                used_surname = True
                continue
            ok = False
            break
        if ok:
            return "surname" if used_surname else "tokens"
    return None


def gold_in(
    text_norm: str, gold_answers: list[str], lenient: bool = False, question: str = ""
) -> bool:
    return gold_match(text_norm, gold_answers, lenient, question) is not None


def verify(answer: str, gold_answers: list[str] | None = None, question: str = "") -> dict:
    sources = parse_sources(answer)
    checked = []
    for title, quote in sources:
        text = article_text(title)
        # Short quotes count only when they are an entire table cell or line ("Kensō Soai").
        too_short = len(norm(quote).split()) < MIN_QUOTE_WORDS and norm(quote) not in (
            article_cells(title) if text else frozenset()
        )
        valid = (
            bool(text)
            and not too_short
            and (quote_in_article(quote, text) or norm(quote) in article_cells(title))
        )
        checked.append(
            {
                "title": title,
                "quote": quote,
                "article_found": text is not None,
                "too_short": too_short,
                "valid": valid,
                "has_gold": bool(gold_answers)
                and gold_in(norm(quote), gold_answers, lenient=True, question=question),
            }
        )
    valid = [c for c in checked if c["valid"]]
    return {
        "n_quotes": len(checked),
        "n_valid": len(valid),
        "quote_validity": len(valid) / len(checked) if checked else None,
        # the gold answer appears in the verified quotes (parts of "A and B" may come from different quotes)
        # A short whole-cell quote ("Kensō Soai") can complete the evidence but never carry it alone.
        "supported": (
            (
                any(len(norm(c["quote"]).split()) >= MIN_QUOTE_WORDS for c in valid)
                and gold_in(
                    " ".join(norm(c["quote"]) for c in valid),
                    gold_answers,
                    lenient=True,
                    question=question,
                )
            )
            if gold_answers
            else None
        ),
        # how the gold answer was found in the verified quotes: exact / tokens / surname
        "support_match": (
            gold_match(
                " ".join(norm(c["quote"]) for c in valid),
                gold_answers,
                lenient=True,
                question=question,
            )
            if gold_answers and valid
            else None
        ),
        "quotes": checked,
    }
