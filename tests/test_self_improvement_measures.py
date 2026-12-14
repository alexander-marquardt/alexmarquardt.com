"""The counting of scripts/self_improvement_measures.py, pinned on fixed data (#47)."""

from __future__ import annotations

import datetime as dt
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import self_improvement_measures as m  # noqa: E402


def issue(day: str, body: str) -> dict:
    return {"createdAt": f"{day}T12:00:00Z", "body": body}


class OriginTest(unittest.TestCase):
    def test_the_maintainer_by_name_quote_or_request(self):
        for source in (
            "maintainer",
            "the maintainer, 2026-11-21, relayed by the laptop",
            "Maintainer ruling 2026-11-21",
            "- Maintainer ruling 2026-11-20",
            "alex, on the demo",
            '"I want clean code across all repos"',
            "elastic/prism#11747 (the maintainer's request of 2026-11-02)",
        ):
            with self.subTest(source=source):
                self.assertEqual(m.origin(f"Source: {source}\nFiled-Because: x\n"), "maintainer")

    def test_any_other_source_is_the_system(self):
        for source in ("coordinator", "gap", "the merge-audit job on the push of abc1234", "follow-up"):
            with self.subTest(source=source):
                self.assertEqual(m.origin(f"Source: {source}\n"), "system")

    def test_no_source_line(self):
        self.assertEqual(m.origin("Proposed by the maintainer, 2026-12-14.\n"), "no_source_line")
        self.assertEqual(m.origin(""), "no_source_line")
        self.assertEqual(m.origin(None), "no_source_line")
        # A `Source:` inside a line is not the line.
        self.assertEqual(m.origin("The Source: line is required.\n"), "no_source_line")

    def test_the_first_source_line_decides(self):
        self.assertEqual(m.origin("Source: gap\n\nSource: maintainer\n"), "system")


class ChannelTest(unittest.TestCase):
    def test_channels(self):
        cases = {
            "coordinator": "coordinator",
            "coordinator (laptop run)": "coordinator",
            "VM coordinator failed to": "coordinator",
            "VM (2026-12-01T10:00Z reply), filed by the coordinator": "coordinator",
            "vm-request (agentops prod wake)": "coordinator",
            "gap": "gap",
            "debug gap stated by job 20261201T0000-i": "gap",
            "debug-gap": "gap",
            "the merge-audit job on the push of abc1234": "merge_audit",
            "follow-up of alexander-marquardt/agentops#1": "follow_up",
            "review-finding (elastic/prism#1 at abc, finding 2)": "review_finding",
            "static-analysis review, 2026-06-27": "review_finding",
            "nightly": "nightly",
            "flake": "flake",
            "agent": "agent",
            "friction line from the slice 1 agent": "agent",
            "incident": "other",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(m.channel(f"Source: {source}\n"), expected)


class MonthsTest(unittest.TestCase):
    def test_the_last_month_ends_on_the_day_measured(self):
        self.assertEqual(
            m.months("2026-11", dt.date(2027, 1, 5)),
            [
                ("2026-11", "2026-11-01", "2026-11-30"),
                ("2026-12", "2026-12-01", "2026-12-31"),
                ("2027-01", "2027-01-01", "2027-01-05"),
            ],
        )


class CountIssuesTest(unittest.TestCase):
    def test_counts_by_month_origin_and_channel(self):
        issues = [
            issue("2026-11-01", "Source: maintainer\n"),
            issue("2026-11-15", "Source: coordinator\n"),
            issue("2026-11-30", "Source: gap\n"),
            issue("2026-11-30", "Source: gap\n"),
            issue("2026-11-20", "no line\n"),
            issue("2026-12-02", "Source: follow-up\n"),
            issue("2026-12-03", "Source: incident\n"),
            issue("2026-12-09", "Source: maintainer\n"),  # after the last day: not counted
            issue("2026-10-31", "Source: gap\n"),  # before the first period: not counted
        ]
        periods = m.months("2026-11", dt.date(2026, 12, 8))
        got = m.count_issues(issues, periods)
        self.assertEqual(sorted(got), ["2026-11", "2026-12"])
        november = got["2026-11"]
        self.assertEqual(
            {k: november[k] for k in ("first_day", "last_day", "issues", "maintainer", "system", "no_source_line")},
            {"first_day": "2026-11-01", "last_day": "2026-11-30", "issues": 5,
             "maintainer": 1, "system": 3, "no_source_line": 1},
        )
        self.assertEqual(november["system_share_of_labelled"], 0.75)  # 3 of the 4 with a line
        self.assertEqual(november["system_channels"]["coordinator"], 1)
        self.assertEqual(november["system_channels"]["gap"], 2)
        self.assertEqual(sum(november["system_channels"].values()), 3)
        december = got["2026-12"]
        self.assertEqual((december["last_day"], december["issues"], december["system"]), ("2026-12-08", 2, 2))
        self.assertEqual(december["system_channels"]["other"], 1)

    def test_a_month_with_no_labelled_issue_has_no_share(self):
        got = m.count_issues([issue("2026-11-02", "no line")], m.months("2026-11", dt.date(2026, 11, 30)))
        self.assertIsNone(got["2026-11"]["system_share_of_labelled"])


class RulingsTest(unittest.TestCase):
    TEXT = "\n".join([
        "# The maintainer's standing rulings",
        "",
        "Prose that cites (2026-01-01, x#1) is not a ruling.",
        "- One ruling. (2026-10-31, elastic/prism#1, elastic/prism#2)",
        "- Amended twice. (2026-11-15, a/b#3) Later: (2026-12-01, a/b#4) and (2026-11-15, a/b#5)",
        "- A core line. [2026-11-15 a/b#6] [2026-11-19 a/b#7]",
        "- A ruling that says when: due 2026-12-17, but cites no dated ref.",
        "  - an indented sub-bullet is part of its ruling (2026-09-01, a/b#8)",
    ])

    def test_counts(self):
        self.assertEqual(
            m.rulings_counts(self.TEXT),
            {
                "rulings": 4,
                "undated": 1,
                "first_ruled_by_month": {"2026-10": 1, "2026-11": 2},
                # 2026-11-15 cited twice in one bullet counts once there.
                "citations_by_month": {"2026-10": 1, "2026-11": 3, "2026-12": 1},
            },
        )


class RecordedOutputTest(unittest.TestCase):
    """The committed recorded output is the script's shape, and names no repository."""

    def test_recorded_file(self):
        record = json.loads((ROOT / "data" / "self_improvement_measures.json").read_text())
        for key in ("command", "measured_at", "repositories", "issues_by_origin",
                    "orchestrator_merged_prs", "fleet_merged_prs", "rulings"):
            self.assertIn(key, record)
        for label, month in record["issues_by_origin"].items():
            with self.subTest(month=label):
                self.assertEqual(month["issues"], month["maintainer"] + month["system"] + month["no_source_line"])
                self.assertEqual(sum(month["system_channels"].values()), month["system"])
                self.assertLessEqual(record["orchestrator_merged_prs"][label], record["fleet_merged_prs"][label])
        text = json.dumps(record)
        for name in ("elastic/", "alexander-marquardt/", "prism", "agentops", "agent-ops"):
            self.assertNotIn(name, text)


if __name__ == "__main__":
    unittest.main()
