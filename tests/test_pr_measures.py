"""Pins the counting of scripts/pr_measures.py on fixed data (#43)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import pr_measures  # noqa: E402


def pr(additions, deletions):
    return {"additions": additions, "deletions": deletions}


class TestBackportTitle(unittest.TestCase):
    def test_a_bracketed_version_marks_a_backport(self):
        self.assertTrue(pr_measures.is_backport("[3.14] gh-1234: Fix a leak (GH-5678)"))
        self.assertTrue(pr_measures.is_backport("[3] Fix"))

    def test_other_titles_are_not_backports(self):
        self.assertFalse(pr_measures.is_backport("gh-1234: Fix a leak"))
        self.assertFalse(pr_measures.is_backport("Fix [3.14] docs"))
        self.assertFalse(pr_measures.is_backport("[docs] Fix a typo"))

    def test_counts_only_the_bots_backport_titles(self):
        titles = ["[3.14] gh-1: Fix (GH-2)", "[3.13] gh-1: Fix (GH-2)", "gh-3: Bump a pinned tool"]
        self.assertEqual(pr_measures.count_backports(titles), 2)


class TestSummarise(unittest.TestCase):
    def test_counts_median_and_per_week(self):
        prs = [pr(10, 0), pr(100, 20), pr(300, 200), pr(1, 1), pr(50, 50)]
        self.assertEqual(
            pr_measures.summarise(prs, "2026-10-01", "2026-10-31"),
            {
                "first_day": "2026-10-01",
                "last_day": "2026-10-31",
                "merged": 5,
                "per_week": 1,  # 5 / 31 days * 7 = 1.13
                "median_changed_lines": 100,  # of 2, 10, 100, 120, 500
            },
        )

    def test_an_even_count_takes_the_mean_of_the_two_middle_sizes_rounded(self):
        prs = [pr(1, 0), pr(2, 0), pr(4, 0), pr(9, 0)]
        self.assertEqual(pr_measures.summarise(prs, "2026-11-01", "2026-11-08")["median_changed_lines"], 3)

    def test_an_empty_period_has_no_median(self):
        got = pr_measures.summarise([], "2026-04-01", "2026-04-30")
        self.assertEqual((got["merged"], got["median_changed_lines"], got["per_week"]), (0, None, 0))


class TestCombine(unittest.TestCase):
    def test_sums_the_repositories_and_names_none(self):
        a, b = "2026-10-05", "2026-11-01"  # ISO weeks 41 to 44: 28 days
        periods = [pr_measures.summarise([pr(1, 1)] * n, a, b) for n in (1564, 472, 388, 336)]
        self.assertEqual(
            pr_measures.combine(periods),
            {"first_day": a, "last_day": b, "repositories": 4, "merged": 2760, "per_week": 690},
        )


class TestDays(unittest.TestCase):
    def test_both_ends_are_included(self):
        self.assertEqual(pr_measures.days("2026-10-01", "2026-10-31"), 31)
        self.assertEqual(pr_measures.days("2026-11-08", "2026-11-08"), 1)


if __name__ == "__main__":
    unittest.main()
