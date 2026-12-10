#!/usr/bin/env python3
"""Tests for scripts/check_dollar_amounts.py (issue #41).

    python3 -m unittest discover -s scripts -p 'test_*.py'

The maintainer (2026-12-10): "Please don't put dollar amounts in the blog
article." The check refuses one anywhere under content/; these tests hold it to
the two fixtures the issue names, to the shapes a dollar amount takes, and to
the site as it stands passing with its allowlist.
"""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parent
FIXTURES = SCRIPTS / "fixtures" / "dollar_amounts"
sys.path.insert(0, str(SCRIPTS))

import check_dollar_amounts as check  # noqa: E402


def run(*argv: str) -> tuple[int, str]:
    out = io.StringIO()
    with redirect_stdout(out):
        code = check.main(list(argv))
    return code, out.getvalue()


class TheIssueFixtures(unittest.TestCase):
    def test_a_fixture_stating_940_dollars_fails_naming_file_and_line(self):
        code, out = run("--content", str(FIXTURES / "spend_in_dollars"), "--allow", "")
        self.assertEqual(code, 1)
        self.assertIn("index.md:7:", out)
        self.assertIn("$940", out)
        self.assertIn("shares, ratios or token counts", out)

    def test_a_fixture_stating_a_third_of_spend_passes(self):
        code, out = run("--content", str(FIXTURES / "spend_as_share"), "--allow", "")
        self.assertEqual(code, 0, out)


class TheShapesOfADollarAmount(unittest.TestCase):
    def amounts(self, line: str) -> list[str]:
        return check.dollar_amounts(line)

    def test_a_dollar_sign_before_a_digit_is_an_amount(self):
        for line in ("cost $940", "cost $ 940", "cost US$940", "cost $1.2M", "($15B)"):
            with self.subTest(line=line):
                self.assertTrue(self.amounts(line))

    def test_usd_or_dollars_next_to_a_number_is_an_amount(self):
        for line in ("cost 940 USD", "cost USD 940", "cost 940 dollars", "cost 1 dollar",
                     "cost 2 million dollars", "cost 3.5k USD", "cost 940 US dollars"):
            with self.subTest(line=line):
                self.assertTrue(self.amounts(line))

    def test_dollar_words_and_signs_without_a_number_are_not(self):
        for line in ("a third of spend", "priced in dollars", "the USD rate", "echo $HOME",
                     "a share of 40%", "940 tokens", "$x$ in maths"):
            with self.subTest(line=line):
                self.assertEqual(self.amounts(line), [])


class TheAllowlist(unittest.TestCase):
    def write(self, root: Path, name: str, text: str) -> Path:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_an_allowed_line_passes_and_a_new_amount_in_the_same_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root, "content/a/index.md", "a shopper types under $40\nit cost $940\n")
            allow = self.write(root, "allow.txt", "a/index.md | under $40 | a shopper's query\n")
            code, out = run("--content", str(root / "content"), "--allow", str(allow))
        self.assertEqual(code, 1)
        self.assertIn("a/index.md:2:", out)
        self.assertNotIn("a/index.md:1:", out)

    def test_a_whole_file_entry_allows_every_line_of_that_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root, "content/a/index.md", "strike price $10\nsold at $1000\n")
            allow = self.write(root, "allow.txt", "a/index.md | * | about money\n")
            code, out = run("--content", str(root / "content"), "--allow", str(allow))
        self.assertEqual(code, 0, out)

    def test_an_entry_matching_nothing_fails_so_the_list_cannot_go_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root, "content/a/index.md", "no amount here\n")
            allow = self.write(root, "allow.txt", "a/index.md | under $40 | gone\n")
            code, out = run("--content", str(root / "content"), "--allow", str(allow))
        self.assertEqual(code, 1)
        self.assertIn("matches no line", out)


class TheSiteAsItStands(unittest.TestCase):
    def test_content_passes_with_the_checked_in_allowlist(self):
        code, out = run()
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
