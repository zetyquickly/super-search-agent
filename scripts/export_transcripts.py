"""Export redacted copies of Claude Code session transcripts.

Reads every *.jsonl under the Claude Code project transcripts directory
(skipping memory/), replaces Anthropic API keys and personal email addresses with
placeholders, and writes
copies to ./transcripts/ preserving relative paths. Originals are never modified.

Usage: uv run python scripts/export_transcripts.py
"""

import json
import re
import sys
from pathlib import Path

SRC = Path.home() / ".claude/projects/-Users-emil-Projects-media-wiki"
DST = Path(__file__).resolve().parent.parent / "transcripts"
PLACEHOLDER = "sk-ant-…REDACTED"

EMAIL_PLACEHOLDER = "<email-redacted>"

PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9]+-[A-Za-z0-9_-]{20,}"),
    re.compile(r"sk-ant-[A-Za-z0-9_-]{30,}"),  # fallback
]
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
# Addresses that are not personal: commit trailers and documentation examples.
EMAIL_KEEP = ("noreply@anthropic.com", "@example.com", "@example.org")


def _email(m: re.Match) -> str:
    addr = m.group(0)
    return addr if addr.lower().endswith(EMAIL_KEEP) else EMAIL_PLACEHOLDER


def redact(text: str) -> tuple[str, int]:
    total = 0
    for pat in PATTERNS:
        text, n = pat.subn(PLACEHOLDER, text)
        total += n
    text, n = EMAIL.subn(_email, text)
    return text, total + n


def main() -> int:
    files = sorted(p for p in SRC.rglob("*.jsonl") if "memory" not in p.relative_to(SRC).parts)
    if not files:
        print(f"No transcripts found under {SRC}")
        return 1

    grand_total = 0
    bad_lines: list[tuple[Path, int, str]] = []
    for src in files:
        rel = src.relative_to(SRC)
        dst = DST / rel
        dst.parent.mkdir(parents=True, exist_ok=True)

        count = 0
        out_lines = []
        with src.open("r", encoding="utf-8") as f:
            for lineno, line in enumerate(f, 1):
                new, n = redact(line)
                count += n
                out_lines.append(new)
                if new.strip():
                    try:
                        json.loads(new)
                    except json.JSONDecodeError as e:
                        bad_lines.append((rel, lineno, str(e)))
        dst.write_text("".join(out_lines), encoding="utf-8")
        grand_total += count
        print(f"{count:6d}  {rel}")

    print(f"{grand_total:6d}  TOTAL ({len(files)} files) -> {DST}")

    if bad_lines:
        print(f"\n{len(bad_lines)} output line(s) failed to parse as JSON:")
        for rel, lineno, err in bad_lines:
            print(f"  {rel}:{lineno}: {err}")
        return 2
    print("All output lines parse as JSON.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
