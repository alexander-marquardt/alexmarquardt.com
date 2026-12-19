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
        self.assertIn("a share or a ratio", out)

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


class TheShapesOfATokenTotal(unittest.TestCase):
    """The maintainer, 2026-12-19: "Even raw token counts, as that is easily
    converted". A size per request or per run is fine, as long as the number of
    requests is not given; a count tied to a period, or a total, is not."""

    def totals(self, line: str) -> list[str]:
        return check.token_totals(line)

    def test_a_token_count_tied_to_a_period_or_a_total_is_refused(self):
        for line in ("we used 40M tokens a week", "about 2 million tokens per day",
                     "900k input tokens each month", "1.2M tokens in total",
                     "weekly 40M tokens", "a total of 2 million tokens",
                     "a week's 40M tokens", "3,000,000 cache-read tokens every week"):
            with self.subTest(line=line):
                self.assertTrue(self.totals(line))

    def test_a_size_per_request_or_per_run_passes(self):
        for line in ("median context per request fell from 218k to 101k tokens",
                     "A basic plan run typically uses 200K-500K tokens",
                     "At 150k tokens it adds a note", "a 500-token response to a 100k-token input",
                     "tokens per changed line fell 3.3x", "the same weekly spend",
                     "940 tokens"):
            with self.subTest(line=line):
                self.assertEqual(self.totals(line), [])

    def test_a_token_total_in_content_fails_naming_file_and_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            page = root / "content" / "a" / "index.md"
            page.parent.mkdir(parents=True)
            page.write_text("context fell to 101k tokens\nthe fleet used 40M tokens a week\n", encoding="utf-8")
            code, out = run("--content", str(root / "content"), "--allow", "")
        self.assertEqual(code, 1)
        self.assertIn("a/index.md:2:", out)
        self.assertNotIn("a/index.md:1:", out)
        self.assertIn("no token totals", out)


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
