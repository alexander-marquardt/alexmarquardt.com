"""scripts/reset_measures.py on fixed data: how a recorded report is read, and what the written file may hold."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import reset_measures as rm  # noqa: E402

HEAD = """output per million weighted tokens, 95% bootstrap interval over jobs
| kind | arm | jobs | weighted M | merged PRs | net code lines | net test lines | Done-when lines | issues closed | verdicts | quality |
|---|---|---|---|---|---|---|---|---|---|---|
"""


def line(kind, arm, prs, quality="merged_prs 7; reverted 0.0; followed_up 0.03; fix_rounds_per_merged_pr 0.2"):
    rest = "10.0 [5.0, 20.0] | 40.0 [-4.0, 80.0] | 0.5 [0.4, 0.6] | 0.25 [0.2, 0.3]"
    return f"| {kind} | {arm} | 11 | 12.5 | {prs} | {rest} |  | {quality} |\n"


REPORT = (HEAD + line("impl", "A", "0.9 [0.7, 1.0]") + line("impl", "C", "0.8 [0.6, 0.88]")
          + "| review | C | 9 | 3.2 |  |  |  |  |  | 9.5 [9.1, 9.9] | arm_on_merged 5 |\n"
          + "\nfile list truncated, lines undercounted: o/r#1\n")


def keys_of(value):
    if isinstance(value, dict):
        for key, inner in value.items():
            yield key
            yield from keys_of(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from keys_of(inner)


class ReadTest(unittest.TestCase):
    def test_a_row_is_read_by_its_column_names_and_other_job_kinds_are_left_out(self):
        rows = rm.parse_report(REPORT)
        self.assertEqual(sorted(rows), [("impl", "A"), ("impl", "C")])
        self.assertEqual(rows["impl", "A"]["units"]["merged_prs"], (0.9, 0.7, 1.0))
        self.assertEqual(rows["impl", "A"]["units"]["net_test_lines"], (40.0, -4.0, 80.0))
        self.assertEqual(rows["impl", "A"]["quality"]["fix_rounds_per_merged_pr"], 0.2)

    def test_a_report_with_no_table_or_an_unreadable_cell_is_refused(self):
        for text in ("no table here\n", HEAD, HEAD + line("impl", "A", "n/a")):
            with self.subTest(text[-40:]), self.assertRaises(ValueError):
                rm.parse_report(text)

    def test_an_arm_read_before_it_was_old_enough_is_refused(self):
        with self.assertRaises(ValueError):
            rm.parse_report(HEAD + line("impl", "A (incomplete)", "0.9 [0.7, 1.0]"))


class RatioTest(unittest.TestCase):
    def test_every_output_figure_is_divided_by_the_control_s_estimate(self):
        rows = rm.parse_report(REPORT)
        out = rm.against(rows, rows, "C", {"A": "summary", "C": "control"})
        self.assertEqual(out["impl"]["summary"]["output_per_token"]["merged_prs"],
                         {"ratio": 1.125, "low": 0.875, "high": 1.25})
        self.assertEqual(out["impl"]["control"]["output_per_token"]["merged_prs"],
                         {"ratio": 1.0, "low": 0.75, "high": 1.1})

    def test_only_intervals_that_do_not_meet_are_reported_as_separated(self):
        apart = rm.parse_report(HEAD + line("impl", "A", "0.9 [0.89, 1.0]") + line("impl", "C", "0.8 [0.6, 0.88]"))
        touching = rm.parse_report(HEAD + line("impl", "A", "0.9 [0.88, 1.0]") + line("impl", "C", "0.8 [0.6, 0.88]"))
        names = {"A": "summary", "C": "control"}
        self.assertEqual(rm.separated(apart, names),
                         [{"kind": "impl", "unit": "merged_prs", "higher": "summary", "lower": "control"}])
        self.assertEqual(rm.separated(touching, names), [])


class FileTest(unittest.TestCase):
    """The committed file: what the article may quote, and what a reader must not be able to work out."""

    def setUp(self):
        self.doc = json.loads((ROOT / "data" / "reset_measures.json").read_text())

    def test_no_job_count_token_total_or_merged_pr_count_is_in_the_file(self):
        self.assertEqual(set(keys_of(self.doc)) & {"jobs", "weighted", "weighted_m", "per_m", "total"}, set())
        for block in (*self.doc["arms"].values(), self.doc["summary_without_instructions"], self.doc["first_trial"]):
            for arms in block["figures"].values():
                for arm in arms.values():
                    self.assertEqual(set(arm), {"output_per_token", "quality"})
                    self.assertNotIn("merged_prs", arm["quality"])

    def test_the_three_arms_are_there_at_both_cutoffs_and_the_control_is_one(self):
        self.assertEqual(sorted(self.doc["arms"]), ["within_24h", "within_72h"])
        for block in self.doc["arms"].values():
            for kind in ("impl", "fix"):
                self.assertEqual(sorted(block["figures"][kind]),
                                 ["checkpoint_120k", "checkpoint_150k", "summary_120k"])
                for figure in block["figures"][kind]["checkpoint_150k"]["output_per_token"].values():
                    self.assertEqual(figure["ratio"], 1.0)


if __name__ == "__main__":
    unittest.main()
