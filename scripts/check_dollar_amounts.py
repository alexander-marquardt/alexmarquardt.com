#!/usr/bin/env python3
"""Refuse a dollar amount or a token total in the site's content (issue #41).

    python3 scripts/check_dollar_amounts.py

The maintainer (2026-12-10): "Please don't put dollar amounts in the blog
article." What a piece of work cost is stated as a share or a ratio, never in dollars
and never as a raw token count (the maintainer, 2026-12-19: "Even raw token
counts, as that is easily converted"). This scans every Markdown file under ``content/`` and
fails on:

* a ``$`` (or ``US$``) before a digit: ``$940``, ``$ 940``, ``$1.2M``;
* ``USD``, ``dollar`` or ``dollars`` next to a number: ``940 USD``,
  ``USD 940``, ``2 million dollars``.

It also fails on a **token total**: a token count tied to a period or stated
as a total, which a reader can multiply by a price (the maintainer,
2026-12-19: "Even raw token counts, as that is easily converted"):

* a count followed by a period: ``40M tokens a week``, ``2 million tokens per
  day``, ``900k input tokens each month``;
* a period or "total" before a count: ``weekly 40M tokens``, ``a total of 2
  million tokens``, ``1.2M tokens in total``.

The size of one request or one run is allowed (``context fell from 218k to
101k tokens``, ``a basic run uses 200K-500K tokens``), as long as the article
never says exactly how many requests or runs there were. This check cannot see
that second half; the maintainer's review of every article before it is
published does.

Each refusal names the file and line. A ``$`` with no digit after it
(``$HOME``, ``$x$``) and the words with no number beside them pass.

Dollar amounts that are not the cost of anything the articles describe -- a
shopper's quoted search query, product prices in a catalogue, the
share-options article -- are listed in ``scripts/dollar_amounts_allowed.txt``,
each with the text its line contains and why. An entry that matches no line
fails, so the list cannot outlive the text it allows. A new article gets no
entry: rewrite the amount instead.

Both workflows run it before ``hugo`` builds: the tests one on every pull
request and push to main, the deploy one before anything is published.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CONTENT = REPO / "content"
ALLOWLIST = Path(__file__).resolve().parent / "dollar_amounts_allowed.txt"

_NUMBER = r"\d[\d,]*(?:\.\d+)?"
_SCALE = r"(?:[kKmMbB]n?\b|\s*(?i:thousand|million|billion|trillion)\b)?"
_WORD = r"(?:USD|US\s+(?i:dollars?)|(?i:dollars?))\b"
AMOUNT = re.compile(
    "|".join(
        (
            # $940, $ 940, US$940, $1.2M, $15B
            r"(?:\bUS)?\$\s?" + _NUMBER + _SCALE,
            # 940 USD, 3.5k USD, 2 million dollars, 940 US dollars, 1 dollar
            r"\b" + _NUMBER + _SCALE + r"\s*" + _WORD,
            # USD 940
            r"\bUSD\s?" + _NUMBER + _SCALE,
        )
    )
)

_TOKENS = r"(?:(?:input|output|cache|cached|cache-read|cache-write|context|prompt)[ -])?(?i:tokens?)\b"
_PERIOD = r"(?i:(?:per|a|an|each|every)\s+(?:day|week|month|year|quarter)|in\s+total|in\s+all|altogether)\b"
_PERIOD_BEFORE = r"(?i:daily|weekly|monthly|yearly|annual|a\s+total\s+of|total(?:l?ing)?|(?:a|one)\s+(?:day|week|month|year)'s)"
_TOKEN_COUNT = r"\b" + _NUMBER + _SCALE + r"\s*" + _TOKENS
TOKEN_TOTAL = re.compile(
    "|".join(
        (
            # 40M tokens a week, 2 million tokens per day, 1.2M tokens in total
            _TOKEN_COUNT + r"(?:\s+[\w-]+){0,2}?\s+" + _PERIOD,
            # weekly 40M tokens, a total of 2 million tokens, a week's 40M tokens
            r"\b" + _PERIOD_BEFORE + r"(?:\s+[\w-]+){0,2}?\s+" + _NUMBER + _SCALE + r"\s*" + _TOKENS,
        )
    )
)

ADVICE = "state it as a share or a ratio instead (issue #41)"


def token_totals(line: str) -> list[str]:
    """Every token count on ``line`` tied to a period or stated as a total, as written."""
    return [match.group(0).strip() for match in TOKEN_TOTAL.finditer(line)]


def dollar_amounts(line: str) -> list[str]:
    """Every dollar amount on ``line``, as written."""
    return [match.group(0).strip() for match in AMOUNT.finditer(line)]


@dataclass
class Entry:
    path: str
    fragment: str
    reason: str
    lineno: int
    used: bool = False

    def allows(self, path: str, line: str) -> bool:
        return self.path == path and (self.fragment == "*" or self.fragment in line)


def read_allowlist(path: Path | None) -> list[Entry]:
    if path is None:
        return []
    entries = []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.split(" | ")]
        if len(parts) != 3 or not all(parts):
            raise SystemExit(f"{path}:{lineno}: an entry is `<path under content/> | <text its line contains, or *> | <why>`")
        entries.append(Entry(parts[0], parts[1], parts[2], lineno))
    return entries


def scan(content: Path, entries: list[Entry]) -> list[str]:
    problems = []
    for file in sorted(content.rglob("*.md")):
        rel = file.relative_to(content).as_posix()
        for lineno, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            amounts = dollar_amounts(line) + token_totals(line)
            if not amounts:
                continue
            allowed = [entry for entry in entries if entry.allows(rel, line)]
            for entry in allowed:
                entry.used = True
            if allowed:
                continue
            shown = ", ".join(f'"{amount}"' for amount in amounts)
            problems.append(
                f"{file}:{lineno}: cost figure {shown}: articles state no dollar amounts and no token totals; {ADVICE}"
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--content", type=Path, default=CONTENT, help="the tree to scan (default: content/)")
    parser.add_argument(
        "--allow", default=str(ALLOWLIST), help="the allowlist file; an empty value allows nothing"
    )
    args = parser.parse_args(argv)
    allow_path = Path(args.allow) if args.allow else None
    entries = read_allowlist(allow_path)
    problems = scan(args.content, entries)
    for entry in entries:
        if not entry.used:
            problems.append(
                f"{allow_path}:{entry.lineno}: allowlist entry `{entry.path} | {entry.fragment}` matches no line "
                "with a dollar amount; delete it"
            )
    for problem in problems:
        print(problem)
    if problems:
        print(f"check_dollar_amounts: {len(problems)} problem(s)")
        return 1
    print(f"check_dollar_amounts: no dollar amount or token total under {args.content}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
