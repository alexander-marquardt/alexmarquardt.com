#!/usr/bin/env python3
"""Record the "who does the work" figures of the self-improvement article.

The flagship article on an agent orchestrator that improves itself (issue #47)
claims that most of the fleet's machinery was filed, built and merged by the
fleet itself, with the maintainer setting rulings. This script measures the
figures behind that claim and writes them to data/self_improvement_measures.json,
the file the article reads its figures from (#43's rule: every figure comes
from a committed recorded output).

What each field means:

- `issues_by_origin`: the issues opened in each UTC month in the fleet's
  repositories, by the origin their `Source:` line names. The fleet's filing
  tool writes that line at the top of every issue it files. An issue counts
  under:
  - `maintainer` when its first `Source:` line starts with `maintainer`,
    `the maintainer` or `alex`, starts with a quotation mark (his own words),
    or names `the maintainer's request` (the maintainer asked for it);
  - `system` when it has a `Source:` line naming anything else: one of the
    fleet's own channels, such as the coordinator, a gap a job found, the
    merge-audit job, a dated follow-up or a review finding;
  - `no_source_line` when it has none (issues opened before the line was
    required, the maintainer's own hand-written issues, and slices that carry
    a `Spec:` line instead).
  `system_channels` splits `system` by the channel (see CHANNELS); a channel
  not listed there counts as `other`. Pull requests are not issues and are not
  counted.
- `orchestrator_merged_prs`: the pull requests merged in each UTC month into
  the repository that holds the orchestration code (its scheduler, gates and
  hooks), against `fleet_merged_prs`, the merged PRs of all the fleet's
  repositories together. A PR counts in a month when GitHub's search finds it
  with `is:pr is:merged merged:<first day>..<last day>`.
- `rulings`: the maintainer's standing rulings, from the rulings file the
  fleet reads (one bullet a ruling). `first_ruled_by_month` counts each bullet
  under the month of its earliest dated citation, `(YYYY-MM-DD, <ref>)` or
  `[YYYY-MM-DD <ref>]`; `citations_by_month` counts every dated citation,
  since a ruling that is amended cites each date it changed. A bullet with no
  dated citation counts under `undated`.
- The current month is counted up to `measured_at`, and `last_day` says so.

The output holds aggregate counts only: no issue title, number, body text or
repository name. The repositories and the rulings file are passed on the
command line and are never written to the file.

Run it again with the command in the file's `command` field. The counting
(`origin`, `channel`, `count_issues`, `rulings_counts`) is pinned on fixed data
by tests/test_self_improvement_measures.py.
"""

from __future__ import annotations

import argparse
import calendar
import datetime as dt
import json
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

SOURCE_LINE = re.compile(r"^Source:\s*(.*)$", re.MULTILINE)
MAINTAINER = re.compile(
    r"^[-\s]*(the\s+)?(maintainer|alex)\b"  # "maintainer", "the maintainer, 2026-11-21", "- Maintainer ruling"
    r"|^[\"\u201c]"                          # his own words, quoted
    r"|the maintainer's request",
    re.IGNORECASE,
)

# The fleet's own filing channels, matched on the start of the `Source:` value.
# Order matters: the first match wins.
CHANNELS = (
    ("coordinator", re.compile(r"^(the\s+)?(vm|laptop|coordinator)\b|^vm-", re.IGNORECASE)),
    ("gap", re.compile(r"^(debug[- ])?gap\b", re.IGNORECASE)),
    ("merge_audit", re.compile(r"^(the\s+)?merge-audit\b", re.IGNORECASE)),
    ("follow_up", re.compile(r"^follow-?up\b", re.IGNORECASE)),
    ("review_finding", re.compile(r"^review(-finding|er)?\b|\breview\b", re.IGNORECASE)),
    ("nightly", re.compile(r"^nightly\b", re.IGNORECASE)),
    ("flake", re.compile(r"^flake\b", re.IGNORECASE)),
    ("agent", re.compile(r"^(an?\s+)?agent\b|^agentops\b|^v3\b|^friction line\b", re.IGNORECASE)),
)
CHANNEL_NAMES = tuple(name for name, _ in CHANNELS) + ("other",)

CITATION = re.compile(r"\((20\d\d-\d\d-\d\d),\s|\[(20\d\d-\d\d-\d\d)\s")

ISSUES = """
query($owner: String!, $name: String!, $after: String) {
  repository(owner: $owner, name: $name) {
    issues(first: 100, after: $after, orderBy: {field: CREATED_AT, direction: ASC}) {
      pageInfo { hasNextPage endCursor }
      nodes { createdAt body }
    }
  }
}
"""

COUNT = """
query($q: String!) { search(query: $q, type: ISSUE, first: 1) { issueCount } }
"""


def source_value(body: str) -> str | None:
    """The value of the issue's first `Source:` line, or None when it has none."""
    match = SOURCE_LINE.search(body or "")
    return match.group(1).strip() if match else None


def origin(body: str) -> str:
    """`maintainer`, `system` or `no_source_line`, by the issue's `Source:` line."""
    value = source_value(body)
    if value is None:
        return "no_source_line"
    return "maintainer" if MAINTAINER.search(value) else "system"


def channel(body: str) -> str:
    """The system channel the `Source:` line names, `other` when none matches."""
    value = source_value(body) or ""
    for name, pattern in CHANNELS:
        if pattern.search(value):
            return name
    return "other"


def months(first: str, last_day: dt.date) -> list[tuple[str, str, str]]:
    """Each UTC month from `first` (YYYY-MM) to the month of last_day: (label, first day, last day).

    The last month ends on last_day.
    """
    year, month = (int(part) for part in first.split("-"))
    out = []
    while (year, month) <= (last_day.year, last_day.month):
        end = dt.date(year, month, calendar.monthrange(year, month)[1])
        end = min(end, last_day)
        out.append((f"{year:04d}-{month:02d}", f"{year:04d}-{month:02d}-01", end.isoformat()))
        month += 1
        if month == 13:
            year, month = year + 1, 1
    return out


def count_issues(issues: list[dict], periods: list[tuple[str, str, str]]) -> dict:
    """Per month: the issues by origin, and the system ones by channel.

    Each issue is `{"createdAt": "<ISO time>", "body": str}`; one created
    outside every period is not counted.
    """
    out = {}
    for label, first, last in periods:
        in_month = [i for i in issues if first <= i["createdAt"][:10] <= last]
        origins = Counter(origin(i["body"]) for i in in_month)
        channels = Counter(channel(i["body"]) for i in in_month if origin(i["body"]) == "system")
        total = len(in_month)
        labelled = origins["maintainer"] + origins["system"]
        out[label] = {
            "first_day": first,
            "last_day": last,
            "issues": total,
            "maintainer": origins["maintainer"],
            "system": origins["system"],
            "no_source_line": origins["no_source_line"],
            "system_share_of_labelled": round(origins["system"] / labelled, 3) if labelled else None,
            "system_channels": {name: channels[name] for name in CHANNEL_NAMES},
        }
    return out


def rulings_counts(text: str) -> dict:
    """The rulings file's bullets by the month first ruled, and its citations by month."""
    first_ruled: Counter = Counter()
    citations: Counter = Counter()
    bullets = undated = 0
    for line in text.splitlines():
        if not line.startswith("- "):
            continue
        bullets += 1
        dates = [a or b for a, b in CITATION.findall(line)]
        if not dates:
            undated += 1
            continue
        first_ruled[min(dates)[:7]] += 1
        for date in set(dates):
            citations[date[:7]] += 1
    return {
        "rulings": bullets,
        "undated": undated,
        "first_ruled_by_month": dict(sorted(first_ruled.items())),
        "citations_by_month": dict(sorted(citations.items())),
    }


def _graphql(query: str, **variables: str) -> dict | None:
    """One GraphQL call through gh; None when it fails three times."""
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for name, value in variables.items():
        args += ["-f", f"{name}={value}"]
    for attempt in range(3):
        run = subprocess.run(args, capture_output=True, text=True)
        if run.returncode == 0:
            return json.loads(run.stdout)["data"]
        print(f"graphql {variables}: {run.stderr.strip()[:200]}", file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    return None


def fetch_issues(repo: str) -> list[dict]:
    """Every issue of the repository: its creation time and body."""
    owner, name = repo.split("/")
    out: list[dict] = []
    after = None
    while True:
        variables = {"owner": owner, "name": name}
        if after:
            variables["after"] = after
        data = _graphql(ISSUES, **variables)
        if data is None:
            raise SystemExit(f"could not read the issues of a repository after {len(out)} issues")
        page = data["repository"]["issues"]
        out.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            return out
        after = page["pageInfo"]["endCursor"]


def merged_count(repo: str, first: str, last: str) -> int:
    """The PRs merged into the repository between first and last, both days included."""
    data = _graphql(COUNT, q=f"repo:{repo} is:pr is:merged merged:{first}..{last}")
    if data is None:
        raise SystemExit("could not count a repository's merged PRs")
    return data["search"]["issueCount"]


def _rulings_commit(path: Path) -> str | None:
    """The commit of the repository the rulings file is read from, if it is in one."""
    run = subprocess.run(
        ["git", "-C", str(path.parent), "rev-parse", "HEAD"], capture_output=True, text=True
    )
    return run.stdout.strip() or None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", action="append", required=True,
                        help="a fleet repository, owner/name (once for each)")
    parser.add_argument("--orchestrator", required=True,
                        help="the repository that holds the orchestration code, owner/name")
    parser.add_argument("--rulings", required=True, type=Path, help="the rulings file the fleet reads")
    parser.add_argument("--since", default="2026-04", help="the first month, YYYY-MM")
    parser.add_argument("--out", type=Path, default=Path("data/self_improvement_measures.json"))
    args = parser.parse_args()

    now = dt.datetime.now(dt.timezone.utc)
    periods = months(args.since, now.date())
    repos = sorted(set(args.repo) | {args.orchestrator})

    issues: list[dict] = []
    for repo in repos:
        issues.extend(fetch_issues(repo))

    orchestrator, fleet = {}, {}
    for label, first, last in periods:
        orchestrator[label] = merged_count(args.orchestrator, first, last)
        fleet[label] = sum(merged_count(repo, first, last) for repo in repos)

    record = {
        "command": (
            "python3 scripts/self_improvement_measures.py --repo <owner/name> (once for each fleet "
            "repository) --orchestrator <the orchestration code's owner/name> --rulings <the "
            f"orchestration repository's rulings file> --since {args.since}"
        ),
        "measured_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repositories": len(repos),
        "issues_by_origin": count_issues(issues, periods),
        "orchestrator_merged_prs": orchestrator,
        "fleet_merged_prs": fleet,
        "rulings": {
            "commit": _rulings_commit(args.rulings),
            **rulings_counts(args.rulings.read_text()),
        },
    }
    args.out.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")
    print(f"wrote {args.out}: {len(issues)} issues, {len(periods)} months")
    return 0


if __name__ == "__main__":
    sys.exit(main())
