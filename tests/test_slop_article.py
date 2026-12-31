"""The "AI slop" article quotes only what data/slop_measures.json records (issue #32, slice 2).

Run: python3 -m unittest discover -s tests
"""
import json
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ARTICLE = os.path.join(ROOT, "content", "ai-tools", "ai-slop-coding-agents-measured", "index.md")
GUARDRAILS = os.path.join(ROOT, "content", "ai-tools", "coding-agents-codebase-under-control", "index.md")
URL = "/ai-tools/ai-slop-coding-agents-measured/"


def read(path):
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read()


def table(text, first_header):
    """The body rows, as lists of cells, of the table whose first header cell is `first_header`."""
    m = re.search(r"^\| " + re.escape(first_header) + r" \|.*\n\|[-:| ]+\|\n((?:\|.*\n)+)", text, re.M)
    return [[c.strip() for c in line.strip("|").split("|")] for line in m.group(1).splitlines()] if m else []


class ArticleTest(unittest.TestCase):
    def setUp(self):
        self.text = read(ARTICLE)
        self.data = json.loads(read(os.path.join(ROOT, "data", "slop_measures.json")))

    def test_the_checks_table_says_what_the_recorded_run_says_of_each_check(self):
        want = [[f["floor"], f"`{f['check']}`", "yes" if f["fails_the_pr"] else "no"]
                for f in self.data["floors"]]
        self.assertEqual(table(self.text, "What it checks"), want)

    def test_the_weekly_table_holds_the_recorded_weeks(self):
        by_week = {name: {r["week"]: r for r in self.data[name]} for name in ("weeks", "red", "rounds")}
        rows = table(self.text, "ISO week")
        self.assertTrue(rows, "no weekly table")
        self.assertEqual([r[0] for r in rows], [r["week"][5:] for r in self.data["rounds"]])
        for week, *cells in rows:
            merges, red, rounds = (by_week[n]["2026-" + week] for n in ("weeks", "red", "rounds"))
            self.assertEqual(cells, [str(merges["merged_prs"]), str(merges["reverts"]),
                                     str(merges["main_repairs"]), str(red["hours_red"]),
                                     str(red["median_red_to_green_minutes"]),
                                     f"{rounds['fix_rounds_per_pr']:.2f}"], week)

    def test_the_article_links_the_data_file(self):
        self.assertIn("/blob/main/data/slop_measures.json", self.text)

    def test_the_guardrails_objection_names_ai_slop_and_links_the_article(self):
        entry = [p for p in read(GUARDRAILS).split("\n\n") if p.startswith('**"This is AI slop."**')]
        self.assertEqual(len(entry), 1)
        self.assertIn(URL, entry[0])


if __name__ == "__main__":
    unittest.main()
