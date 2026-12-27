"""Pins each count scripts/slop_measures.py makes, on fixed data (issue #32, slice 1).

Run: python3 -m unittest discover -s tests
"""
import json
import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import slop_measures as sm  # noqa: E402

# Monday 2026-10-12 00:00 UTC opens ISO week 2026-W42.
W42 = 1791763200
DAY = 86400


def log(*rows):
    return "\n".join(f"{ts}\t{subject}" for ts, subject in rows) + "\n"


COMMITS = sm.parse_log(log(
    (W42 + 1 * DAY, "feat(engine): a thing (#10)"),
    (W42 + 2 * DAY, 'Revert "feat(engine): a thing (#10)" (#11)'),
    (W42 + 3 * DAY, "chore: a direct push with no PR number"),
    (W42 + 7 * DAY + 1, "fix(main-red): the test reads the new key (#12) (#13)"),
    (W42 + 7 * DAY + 2, "fix(main-red): revert #13 (#14)"),
    (W42 + 7 * DAY + 3, "revert(config): restore the old type (#15)"),
    (W42 + 7 * DAY + 4, "docs: a page (#16)"),
    (W42 + 7 * DAY + 5, "feat(studio): a panel (#17)"),
))


class WeeklyTest(unittest.TestCase):
    def test_counts_merges_reverts_and_main_repairs_per_iso_week(self):
        rows = sm.weekly(COMMITS, now=W42 + 8 * DAY)
        self.assertEqual(rows, [
            {"week": "2026-W42", "merged_prs": 2, "reverts": 1, "reverts_per_100": 50.0,
             "main_repairs": None, "main_repairs_per_100": None},
            {"week": "2026-W43", "merged_prs": 5, "reverts": 2, "reverts_per_100": 40.0,
             "main_repairs": 1, "main_repairs_per_100": 20.0},
        ])

    def test_an_empty_week_between_merges_reads_zero_merges(self):
        commits = sm.parse_log(log((W42, "a (#1)"), (W42 + 14 * DAY, "b (#2)")))
        rows = sm.weekly(commits, now=W42 + 14 * DAY)
        self.assertEqual([r["merged_prs"] for r in rows], [1, 0, 1])
        self.assertIsNone(rows[1]["reverts_per_100"])

    def test_a_revert_is_counted_in_each_form_its_subject_takes(self):
        for subject in (
            'Revert "feat(engine): a thing (#10)" (#11)',
            "revert: restore the arrows (#11)",
            "revert(config): restore the old type (#11)",
            "fix(main-red): revert #10 (#11)",
            "fix(main-red): revert #10, feat(engine): a thing (#9) (#11)",
            "fix(product): the menu no longer re-runs the search (revert #10) (#11)",
            "Fix #9: drop the source branch (revert #10 button outline) (#11)",
            "fix(engine,studio)!: revert the hidden policy (#9) (#11)",
            "ci: revert the image pin to 95991d6 (#11)",
        ):
            with self.subTest(subject):
                self.assertEqual(sm.weekly([(W42, subject)], now=W42)[0]["reverts"], 1)

    def test_a_subject_that_only_speaks_of_reverts_is_not_one(self):
        for subject in (
            "feat(ci): the revert safeguards, each with a planted test (#11)",
            "feat(engine): a policy's history and its revert (#9) (#11)",
            "fix(ui): route the pick so a change-and-revert clears both lanes (refs #9) (#11)",
            "ci(ci): a reverted pin passes when the pull request names the branch (#9) (#11)",
            "fix(contract): a pure git revert of merged PRs passes the gate (#9) (#11)",
        ):
            with self.subTest(subject):
                self.assertEqual(sm.weekly([(W42, subject)], now=W42)[0]["reverts"], 0)


def fleet_db(jobs=(), spells=(), main_red=None):
    """An in-memory work.db holding the columns the script reads."""
    db = sqlite3.connect(":memory:")
    db.execute("create table job (repo text, number integer, kind text, state text, outcome text, created text)")
    db.execute("create table red_spell (repo text, since text, ended text not null)")
    db.execute("create table setting (key text primary key, value text)")
    db.executemany("insert into job values (?,?,?,?,?,?)", jobs)
    db.executemany("insert into red_spell values (?,?,?)", spells)
    if main_red is not None:
        db.execute("insert into setting values ('main_red', ?)", (json.dumps(main_red),))
    return db


class RedTest(unittest.TestCase):
    ENDED = ("2026-10-20T10:00:00Z", "2026-10-20T10:30:00Z")

    def test_the_spells_read_are_the_repository_s_ended_ones_and_the_one_still_open(self):
        db = fleet_db(spells=[("o/main", *self.ENDED), ("o/other", "2026-10-20T11:00:00Z", "2026-10-20T12:00:00Z")],
                      main_red={"o/main": {"since": "2026-10-21T12:00:00Z", "fails": ["test"]},
                                "o/other": {"since": "2026-10-21T13:00:00Z", "fails": ["test"]}})
        self.assertEqual(sm.red_spells(db, "o/main"), [self.ENDED, ("2026-10-21T12:00:00Z", None)])

    def test_a_green_main_has_no_open_spell(self):
        for main_red in (None, {}, {"o/main": {}}, {"o/main": {"since": "2026-10-21T12:00:00Z", "fails": []}}):
            with self.subTest(main_red):
                db = fleet_db(spells=[("o/main", *self.ENDED)], main_red=main_red)
                self.assertEqual(sm.red_spells(db, "o/main"), [self.ENDED])

    def test_hours_two_spells_share_count_once(self):
        spells = [("2026-10-20T10:00:00Z", "2026-10-20T12:00:00Z"), ("2026-10-20T11:00:00Z", "2026-10-20T13:00:00Z")]
        self.assertEqual(sm.red_weekly(spells, sm._epoch("2026-10-20T15:00:00Z")), [
            {"week": "2026-W43", "hours_red": 3.0, "spells": 2, "median_red_to_green_minutes": 120}])

    def test_hours_are_split_at_the_week_boundary_and_an_open_spell_runs_to_now_outside_the_median(self):
        spells = [
            ("2026-10-18T23:00:00Z", "2026-10-19T01:00:00Z"),  # Sunday 23:00 to Monday 01:00: 1 h each side
            ("2026-10-20T10:00:00Z", "2026-10-20T10:30:00Z"),
            ("2026-10-21T12:00:00Z", None),
        ]
        now = sm._epoch("2026-10-21T15:00:00Z")
        self.assertEqual(sm.red_weekly(spells, now), [
            {"week": "2026-W42", "hours_red": 1.0, "spells": 1, "median_red_to_green_minutes": 120},
            {"week": "2026-W43", "hours_red": 4.5, "spells": 2, "median_red_to_green_minutes": 30},
        ])


class RoundsTest(unittest.TestCase):
    def test_a_round_is_a_done_fix_job_of_the_repository_that_ended_pushed(self):
        at = "2026-10-20T10:00:00Z"
        db = fleet_db(jobs=[
            ("o/main", 10, "fix", "done", "pushed", at),
            ("o/main", 10, "fix", "done", "pushed", at),
            ("o/main", 12, "fix", "done", "pushed", at),
            ("o/main", 10, "fix", "done", "nothing_to_do", at),
            ("o/main", 10, "fix", "failed", "pushed", at),
            ("o/main", 10, "rebase", "done", "pushed", at),
            ("o/other", 10, "fix", "done", "pushed", at),
        ])
        self.assertEqual(sm.pushed_fix_rounds(db, "o/main"), {10: 2, 12: 1})

    def test_the_log_starts_at_the_repository_s_first_job(self):
        db = fleet_db(jobs=[("o/main", 1, "review", "done", "verdict", "2026-10-20T10:00:00Z"),
                            ("o/main", 1, "fix", "done", "pushed", "2026-10-21T10:00:00Z"),
                            ("o/other", 1, "fix", "done", "pushed", "2026-10-01T10:00:00Z")])
        self.assertEqual(sm.log_start(db, "o/main"), sm._epoch("2026-10-20T10:00:00Z"))
        self.assertIsNone(sm.log_start(fleet_db(), "o/main"))

    def test_a_week_the_log_does_not_cover_from_its_monday_is_left_out(self):
        log_start = W42 + 1 * DAY
        rows = sm.rounds_weekly(COMMITS, {10: 3, 13: 1, 17: 2, 99: 5}, log_start, now=W42 + 8 * DAY)
        self.assertEqual(rows, [{"week": "2026-W43", "merged_prs": 5, "fix_rounds": 3, "fix_rounds_per_pr": 0.6}])


class FloorsTest(unittest.TestCase):
    FILES = {
        "pyproject.toml": "[tool.mypy]\ndisallow_untyped_defs = true\n[tool.coverage.report]\nfail_under = 60\n",
        ".pre-commit-config.yaml": "repos:\n  - hooks:\n      - id: ruff-check\n",
        ".jscpd.json": '{\n  "threshold": 0,\n}\n',
        ".github/workflows/changed-line-mutants.yaml": "# lists each survivor and never fails on one.\n",
    }

    def test_a_floor_fails_the_pr_only_when_its_check_is_required_and_its_line_is_there(self):
        rows = {r["check"]: r for r in sm.floors({"mypy", "test", "jscpd", "audit-grep"}, self.FILES.get)}
        self.assertTrue(rows["mypy"]["fails_the_pr"])
        self.assertEqual(rows["test"]["evidence_line"], "fail_under = 60")
        self.assertTrue(rows["jscpd"]["fails_the_pr"])
        # Required, but its configuration line is absent: not called a gate.
        self.assertFalse(rows["audit-grep"]["fails_the_pr"])
        # Its line is there, but the check is not required: advisory.
        self.assertFalse(rows["pre-commit"]["fails_the_pr"])
        self.assertEqual(rows["changed-line-mutants"]["evidence_line"], "never fails on one")
        self.assertFalse(rows["changed-line-mutants"]["fails_the_pr"])


if __name__ == "__main__":
    unittest.main()
