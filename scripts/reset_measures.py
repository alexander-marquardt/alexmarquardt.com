#!/usr/bin/env python3
"""The figures behind the article on how a coding agent should reset its context (issue #49, slice 1).

The article is written from these numbers, not the other way round. The agent
fleet's own repository ran the experiment and committed its reports. This
script reads those reports at one commit and writes data/reset_measures.json:

    python3 scripts/reset_measures.py --repo <owner/name of the fleet's repository>

What the file holds:

  arms                          the experiment: three arms at the same time,
                                each chain of jobs drawn at random. Read twice,
                                with a pull request counted if it merged within
                                72 h, or within 24 h, of its job's start.
      summary_120k              the same agent continues from a summary of its
                                conversation, made at about 120K tokens of
                                context, and told what to keep
      checkpoint_120k           a new agent starts from a development-state
                                checkpoint, at 120K
      checkpoint_150k           the same at 150K: the control
  summary_without_instructions  the earlier run whose summary was not told what
                                to keep, against the same control. Not
                                randomised: other days, other work.
  first_trial                   that earlier run as it was first read, against
                                the two days before it. Method and reset point
                                changed together, and its token counts left out
                                the requests that write a summary, so it
                                flatters the trial.

and for each arm and kind of job (impl writes a change, fix answers a review
or a failed check):

  output_per_token  what landed per weighted token, as a ratio to the control's
                    estimate: 1.1 is 10% more than the control. `low` and
                    `high` are the ends of the arm's own 95% bootstrap interval
                    over jobs, divided by the same number; they are not an
                    interval of the ratio, and the control has one too.
  quality           shares of the merged pull requests that were reverted, or
                    followed by a fix, within 7 days; fix jobs and fix rounds
                    per merged pull request.

`separated` lists each pair of arms whose intervals do not meet, per unit of
output. An empty list means that no arm is shown to be better on any unit.
It does not mean that the arms are equal. Net code lines are a weak guide: a few
very large pull requests set their intervals.

Left out on purpose: how many jobs ran, the tokens they used, the output per
million tokens and the number of merged pull requests. Together they give the
token total, which the articles do not state (issue #41).

Its reading is pinned on fixed data by tests/test_reset_measures.py.
"""

import argparse
import itertools
import json
import re
import subprocess

UNITS = {"merged PRs": "merged_prs", "net code lines": "net_code_lines", "net test lines": "net_test_lines",
         "Done-when lines": "done_when_lines", "issues closed": "issues_closed"}
QUALITY = ("reverted", "followed_up", "fix_jobs_per_merged_pr", "fix_rounds_per_merged_pr")
KINDS = ("impl", "fix")
NUMBER = r"-?\d+(?:\.\d+)?"
FIGURE = re.compile(rf"({NUMBER}) \[({NUMBER}), ({NUMBER})\]")

FIXTURES = "tests/fixtures/"
ARMS_72H = FIXTURES + "arm_output_6182/arms/report-72h.md"
ARMS_24H = FIXTURES + "arm_output_6182/arms/report-24h.md"
BEFORE_72H = FIXTURES + "arm_output_6182/before/report-72h.md"
FIRST_TRIAL = FIXTURES + "arm_output_5301_step1/report.md"

CONTROL = "C"
ARMS = {"A": "summary_120k", "B": "checkpoint_120k", "C": "checkpoint_150k"}
UNINSTRUCTED = {"150K-uninstructed": "summary_without_instructions"}
TRIAL = {"250K": "before", "150K": "trial"}


def parse_report(text):
    """{(kind, arm): {"units": {unit: (estimate, low, high)}, "quality": {...}}} of a report's impl and fix rows."""
    table = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in text.splitlines() if ln.startswith("|")]
    if not table or not {"kind", "arm", "quality", *UNITS} <= set(table[0]):
        raise ValueError("no output table in the report")
    rows = {}
    for cells in table[2:]:
        row = dict(zip(table[0], cells))
        if row["kind"] not in KINDS:
            continue
        if "incomplete" in row["arm"]:
            raise ValueError(f"{row['kind']} {row['arm']}: read before the arm was old enough")
        units = {}
        for column, unit in UNITS.items():
            figure = FIGURE.fullmatch(row[column])
            if not figure:
                raise ValueError(f"{row['kind']} {row['arm']}: {column} reads {row[column]!r}")
            units[unit] = tuple(float(n) for n in figure.groups())
        quality = dict(part.split() for part in row["quality"].split(";"))
        rows[row["kind"], row["arm"]] = {"units": units,
                                         "quality": {k: float(quality[k]) for k in QUALITY if k in quality}}
    if not rows:
        raise ValueError("no impl or fix row in the report")
    return rows


def against(rows, control_rows, control, names):
    """Each named arm's figures per kind, every output figure divided by the control arm's estimate."""
    out = {}
    for kind in KINDS:
        for arm, name in names.items():
            if (kind, arm) not in rows:
                continue
            base = control_rows[kind, control]["units"]
            figures = {unit: dict(zip(("ratio", "low", "high"), (round(n / base[unit][0], 3) for n in values)))
                       for unit, values in rows[kind, arm]["units"].items()}
            out.setdefault(kind, {})[name] = {"output_per_token": figures, "quality": rows[kind, arm]["quality"]}
    return out


def separated(rows, names):
    """The pairs of arms whose intervals do not meet, per kind and unit, read on the report's own numbers."""
    out = []
    for kind, unit in itertools.product(KINDS, UNITS.values()):
        arms = [(rows[kind, arm]["units"][unit], name) for arm, name in names.items() if (kind, arm) in rows]
        for (a, a_name), (b, b_name) in itertools.combinations(arms, 2):
            if a[1] > b[2]:
                out.append({"kind": kind, "unit": unit, "higher": a_name, "lower": b_name})
            elif b[1] > a[2]:
                out.append({"kind": kind, "unit": unit, "higher": b_name, "lower": a_name})
    return out


def measures(read):
    """The file's figures; `read` returns a report's text from its path."""
    arms = {"within_72h": parse_report(read(ARMS_72H)), "within_24h": parse_report(read(ARMS_24H))}
    control = arms["within_72h"]
    before = parse_report(read(BEFORE_72H))
    trial = parse_report(read(FIRST_TRIAL))
    return {
        "arms": {cutoff: {"figures": against(rows, rows, CONTROL, ARMS), "separated": separated(rows, ARMS)}
                 for cutoff, rows in arms.items()},
        "summary_without_instructions": {
            "figures": against(before, control, CONTROL, UNINSTRUCTED),
            "separated": separated({**control, **before}, {**ARMS, **UNINSTRUCTED})},
        "first_trial": {"figures": against(trial, trial, "250K", TRIAL), "separated": separated(trial, TRIAL)},
    }


def _gh(*args):
    return subprocess.run(["gh", "api", *args], check=True, capture_output=True, text=True).stdout


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True, help="owner/name of the fleet's repository, for the gh CLI")
    ap.add_argument("--ref", default="main", help="the commit to read the reports at")
    ap.add_argument("--out", default="data/reset_measures.json")
    a = ap.parse_args(argv)
    commit = _gh(f"repos/{a.repo}/commits/{a.ref}", "--jq", ".sha").strip()

    def read(path):
        return _gh(f"repos/{a.repo}/contents/{path}?ref={commit}", "-H", "Accept: application/vnd.github.raw")

    doc = {"command": f"python3 scripts/reset_measures.py --repo <the fleet's repository> --ref {commit}",
           "definitions": "the docstring of scripts/reset_measures.py",
           "sources": [ARMS_72H, ARMS_24H, BEFORE_72H, FIRST_TRIAL], **measures(read)}
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(json.dumps(doc, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
