#!/usr/bin/env python3
"""Record the pull-request figures of the fleet article in data/pr_measures.json.

The article "Guardrails for coding agents" (content/ai-tools/
coding-agents-codebase-under-control) quotes merged-PR counts and median PR
sizes. This script measures them again from the GitHub API and writes them to
data/pr_measures.json, the file the article's figures are read from (#43).

What each field means:

- A pull request counts in a period when GitHub's search finds it with
  `is:pr is:merged merged:<first day>..<last day>`. The days are UTC, and both
  ends are included.
- `changed_lines` of a PR is its additions plus its deletions, as the GitHub
  API reports them. `median_changed_lines` is the median over the period's
  PRs, rounded to a whole line.
- `automated_backports` counts the merged PRs that a repository's backport bot
  opened (CPython's is `miss-islington`) and whose title starts with a
  bracketed version, such as `[3.14] ...`. Backports that a person opened by
  hand do not count.
- `per_week` is `merged / days * 7`, rounded to a whole PR.
- `main_repository` and `four_repositories` hold counts only. The repositories
  behind them are passed on the command line and are never written to the file.
  The public repositories under `comparison` are named, as the article names
  them.

The output holds aggregate counts only: no PR title, number or author.

Run it again with the command in the file's `command` field. The counting
(`summarise`) is pinned on fixed data by tests/test_pr_measures.py.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

# The public repositories the article compares against, by their GitHub names.
COMPARISON = (
    "microsoft/vscode",
    "python/cpython",
    "rust-lang/rust",
    "kubernetes/kubernetes",
)

# Each period: (label, first day, last day), both days included, UTC.
MAIN_MONTHS = (
    ("2026-04", "2026-04-01", "2026-04-30"),
    ("2026-05", "2026-05-01", "2026-05-31"),
    ("2026-06", "2026-06-01", "2026-06-30"),
    ("2026-07", "2026-07-01", "2026-07-31"),
    ("2026-08", "2026-08-01", "2026-08-31"),
    ("2026-09", "2026-09-01", "2026-09-30"),
    ("2026-10", "2026-10-01", "2026-10-31"),
    ("2026-11-01..2026-11-08", "2026-11-01", "2026-11-08"),
)
OCTOBER = ("2026-10", "2026-10-01", "2026-10-31")
# ISO weeks 41 to 44: Monday 5 October to Sunday 1 November.
WEEKS_41_44 = ("2026-W41..2026-W44", "2026-10-05", "2026-11-01")

BACKPORT_TITLE = re.compile(r"^\[\d+(\.\d+)*\]")
# The bot that opens the automated backports, for each compared repository that has one.
BACKPORT_BOT = {"python/cpython": "miss-islington"}
SEARCH_CAP = 1000  # GitHub search returns at most 1,000 results per query.
BATCH = 10  # PRs whose sizes are read in one GraphQL call; more can time out

# Search finds the PRs; their sizes are read by number in a second call. Asking
# search for the sizes too times out (HTTP 502) on pages of large PRs.
SEARCH = """
query($q: String!, $after: String) {
  search(query: $q, type: ISSUE, first: 100, after: $after) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes { ... on PullRequest { number title } }
  }
}
"""


def is_backport(title: str) -> bool:
    """True for a title that starts with a bracketed version, such as `[3.14]`."""
    return bool(BACKPORT_TITLE.match(title))


def count_backports(titles: list[str]) -> int:
    """How many of the bot's PR titles are backports."""
    return sum(1 for title in titles if is_backport(title))


def days(first: str, last: str) -> int:
    """The number of days from first to last, both included."""
    return (dt.date.fromisoformat(last) - dt.date.fromisoformat(first)).days + 1


def summarise(prs: list[dict], first: str, last: str) -> dict:
    """The figures of one period's merged PRs.

    Each PR is `{"additions": int, "deletions": int}`.
    """
    changed = [pr["additions"] + pr["deletions"] for pr in prs]
    return {
        "first_day": first,
        "last_day": last,
        "merged": len(prs),
        "per_week": round(len(prs) / days(first, last) * 7),
        "median_changed_lines": round(statistics.median(changed)) if changed else None,
    }


def combine(periods: list[dict]) -> dict:
    """The sum of several periods' counts over the same days (several repositories)."""
    first, last = periods[0]["first_day"], periods[0]["last_day"]
    merged = sum(p["merged"] for p in periods)
    return {
        "first_day": first,
        "last_day": last,
        "repositories": len(periods),
        "merged": merged,
        "per_week": round(merged / days(first, last) * 7),
    }


def _graphql(query: str, **variables: str) -> dict | None:
    """One GraphQL call through gh; None when it fails twice."""
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for name, value in variables.items():
        args += ["-f", f"{name}={value}"]
    for attempt in range(2):
        run = subprocess.run(args, capture_output=True, text=True)
        if run.returncode == 0:
            return json.loads(run.stdout)["data"]
        print(f"graphql {variables or query[:80]}: {run.stderr.strip()[:200]}", file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    return None


def _sizes(repo: str, numbers: list[int]) -> dict[int, dict]:
    """The additions and deletions of each PR, read by number.

    A batch that fails is split in two, down to a single PR.
    """
    owner, name = repo.split("/")
    fields = " ".join(f"p{n}: pullRequest(number: {n}) {{ additions deletions }}" for n in numbers)
    data = _graphql(f'{{ repository(owner: "{owner}", name: "{name}") {{ {fields} }} }}')
    if data is not None:
        return {int(key[1:]): value for key, value in data["repository"].items()}
    if len(numbers) == 1:
        sys.exit(f"{repo}: no size for one PR")
    half = len(numbers) // 2
    return _sizes(repo, numbers[:half]) | _sizes(repo, numbers[half:])


CACHE: Path | None = None  # --cache-dir: each fetched window is kept, so a re-run resumes


def fetch(repo: str, first: str, last: str) -> list[dict]:
    """Every PR of repo merged from first to last (UTC days, both included).

    A window with more results than search returns is split in two halves.
    """
    q = f"repo:{repo} is:pr is:merged merged:{first}..{last}"
    cached = CACHE / (re.sub(r"[^A-Za-z0-9.-]+", "_", q) + ".json") if CACHE else None
    if cached and cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    page = _graphql(SEARCH, q=q)
    if page is None:
        sys.exit(f"{q}: the search failed")
    count = page["search"]["issueCount"]
    if count > SEARCH_CAP:
        half = days(first, last) // 2
        if half < 1:
            sys.exit(f"{q}: more than {SEARCH_CAP} PRs in one day")
        mid = dt.date.fromisoformat(first) + dt.timedelta(days=half - 1)
        after = mid + dt.timedelta(days=1)
        return fetch(repo, first, mid.isoformat()) + fetch(repo, after.isoformat(), last)
    nodes = list(page["search"]["nodes"])
    while page["search"]["pageInfo"]["hasNextPage"]:
        page = _graphql(SEARCH, q=q, after=page["search"]["pageInfo"]["endCursor"])
        if page is None:
            sys.exit(f"{q}: the search failed")
        nodes += page["search"]["nodes"]
    if len(nodes) != count:
        sys.exit(f"{q}: search counted {count} but returned {len(nodes)}")
    sizes_file = CACHE / ("sizes_" + repo.replace("/", "_") + ".json") if CACHE else None
    sizes: dict[int, dict] = {}
    if sizes_file and sizes_file.exists():
        sizes = {int(k): v for k, v in json.loads(sizes_file.read_text(encoding="utf-8")).items()}
    todo = [n["number"] for n in nodes if n["number"] not in sizes]
    for i in range(0, len(todo), BATCH):
        sizes |= _sizes(repo, todo[i:i + BATCH])
        if sizes_file:  # kept after each batch, so a re-run resumes inside the window
            sizes_file.write_text(json.dumps(sizes), encoding="utf-8")
    prs = [
        {
            "additions": sizes[n["number"]]["additions"],
            "deletions": sizes[n["number"]]["deletions"],
        }
        for n in nodes
    ]
    if cached:
        cached.write_text(json.dumps(prs), encoding="utf-8")
    return prs


def bot_titles(repo: str, bot: str, first: str, last: str) -> list[str]:
    """The titles of the PRs bot opened in repo that merged from first to last."""
    q = f"repo:{repo} is:pr is:merged author:{bot} merged:{first}..{last}"
    titles: list[str] = []
    after: dict[str, str] = {}
    while True:
        page = _graphql(SEARCH, q=q, **after)
        if page is None:
            sys.exit(f"{q}: the search failed")
        titles += [n["title"] for n in page["search"]["nodes"]]
        if not page["search"]["pageInfo"]["hasNextPage"]:
            break
        after = {"after": page["search"]["pageInfo"]["endCursor"]}
    if len(titles) != page["search"]["issueCount"] or len(titles) >= SEARCH_CAP:
        sys.exit(f"{q}: search counted {page['search']['issueCount']} but returned {len(titles)}")
    return titles


def comparison(repo: str, first: str, last: str) -> dict:
    figures = summarise(fetch(repo, first, last), first, last)
    if repo in BACKPORT_BOT:
        figures["automated_backports"] = count_backports(bot_titles(repo, BACKPORT_BOT[repo], first, last))
    return figures


def main_commit(repo: str) -> str:
    out = subprocess.run(
        ["gh", "api", f"repos/{repo}/commits/main", "--jq", ".sha"],
        check=True, capture_output=True, text=True,
    ).stdout
    return out.strip()


def measure(main_repo: str, sister_repos: list[str]) -> dict:
    months = {label: summarise(fetch(main_repo, a, b), a, b) for label, a, b in MAIN_MONTHS}
    label, a, b = WEEKS_41_44
    four = [summarise(fetch(r, a, b), a, b) for r in [main_repo, *sister_repos]]
    label_oct, a_oct, b_oct = OCTOBER
    return {
        "measured_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "main_commit": main_commit(main_repo),
        "command": (
            "python3 scripts/pr_measures.py --main-repo <the main repository's owner/name>"
            " --sister-repo <owner/name> (once for each of the three sister repositories)"
        ),
        "definitions": "the docstring of scripts/pr_measures.py",
        "main_repository": {
            "months": months,
            "april_to_november_8": {"merged": sum(m["merged"] for m in months.values())},
        },
        "four_repositories": {label: combine(four)},
        "comparison": {
            repo: {label_oct: comparison(repo, a_oct, b_oct)}
            for repo in COMPARISON
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--main-repo", required=True, help="owner/name of the main repository")
    ap.add_argument("--sister-repo", action="append", required=True,
                    help="owner/name of a sister repository; give it three times")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "data" / "pr_measures.json"))
    ap.add_argument("--cache-dir", help="keep each fetched window and each PR's size here, so a re-run resumes")
    args = ap.parse_args()
    global CACHE
    if args.cache_dir:
        CACHE = Path(args.cache_dir)
        CACHE.mkdir(parents=True, exist_ok=True)
    if len(args.sister_repo) != 3:
        ap.error("give --sister-repo three times, once for each sister repository")
    record = measure(args.main_repo, args.sister_repo)
    Path(args.out).write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
