---
showtoc: true
title: "Running tens of coding agents on one codebase: the orchestration layer"
date: 2026-12-04
draft: true
slug: coding-agent-fleet-orchestration-layer
tags: ["ai", "agents", "developer-tooling", "claude", "engineering-productivity"]
categories: ["AI-Assisted Development"]
description: "The machinery that lets tens of coding agents work on the same repositories at once: a development loop in which every failure becomes an issue, a scheduler in code that hands out the work, and the parts each added after a failure at scale: lanes, hot-file splits, a merge train, CI run as a capacity problem, and self-healing. Each part comes with one measured number."
---

Two earlier articles covered [the guardrails that keep a codebase sound at 1,600 merged PRs a month](/ai-tools/coding-agents-codebase-under-control/) and [how the same work came to cost a third of the tokens](/ai-tools/agent-fleet-token-efficiency/). Neither covered the machinery that lets tens of agents work on the same repositories at once without trampling each other. That machinery is the subject of this article.

Almost every part of it exists because a specific failure happened at scale, one any team hits once its parallel workers outnumber the files they share. After a description of the loop as a whole, each part is laid out the same way: the failure that made it necessary, the mechanism that answers it, and one number from the fleet's own records, reported as it is.

Unless a section says otherwise, the numbers cover the seven days from 27 November to 4 December 2026. In that week the fleet merged 954 pull requests across seven repositories.

<!-- Deadlocks link: unhide once the deadlocks article (issue #28) is published, and point it at its URL.
Deadlocks, where work waits on other work and nothing moves, get [an article of their own](/ai-tools/DEADLOCKS-SLUG/), so they are only mentioned here.
-->

## The development loop

Every change, whatever its size, goes through the same loop:

1. **An issue.** All work starts as a GitHub issue that says what is wrong or wanted and when it counts as done.
2. **An agent implements it in its own clone**, never a shared checkout, from a brief a script renders from the issue. It writes the change and its tests, and stops after this one task.
3. **A pull request**, opened from the agent's result by code.
4. **CI** runs the tests and gates. A red run is triaged before anything is fixed.
5. **A reviewer agent**, told to look for reasons *not* to merge, reads the PR at its current head. A defect sends a fix round back to an implementing agent.
6. **Merge**, without a person pressing a button.

Two rules turn this from a pipeline into a loop. First, **every failure becomes an issue**: a red main, a flaky test, a stalled job, a gate that refused something it should have let through. That issue goes through the same loop as any feature. Second, **the loop is run by code, not by a model.** A scheduler, plain Python over one SQLite table of jobs, ends the jobs whose processes have exited, picks new work by fixed rules, and starts an agent for each free slot. A slot is one agent allowed to run at a time: today there are ten work slots and four review slots.

Why code rather than an agent deciding what to do next? A rule in code makes the same choice from the same state every time, can be tested on fixed data, and spends no tokens. The [token article](/ai-tools/agent-fleet-token-efficiency/) showed what that did to cost.

Above the scheduler sit two roles that code cannot fill:

- **A coordinator agent** watches the fleet through an hourly digest. When something is stuck or keeps failing, it does not just restart it: it asks why, five times, each answer citing evidence (a log line, a commit, a query). A cause counts as found only when its fix prevents the whole class of failure, and that fix becomes an issue like any other.
- **A human maintainer** sets direction and makes the rulings: how much of the fleet each area gets, and short written decisions on how the fleet works ("a failure is diagnosed before it is mitigated"). A ruling lands as a reviewed change to one file, and retires once code enforces it.

**The number.** In the week, the scheduler started **7,725 agent jobs**:

| Job kind | Started |
|---|---|
| Reviews | 2,125 |
| Implementations | 1,903 |
| Fix rounds | 1,831 |
| Triage of failures and stuck issues | 567 |
| Rethinks of stalled jobs | 380 |
| Rebases | 248 |
| Split jobs for hot files | 82 |
| Other bookkeeping jobs | 589 |

That is about eight agent jobs per merged PR, and only one in four writes new code. Choosing and launching them cost no model tokens.

## Lanes and weights: what to work on next

**The failure.** A single queue ordered by "most important first" lets features crowd out everything else: CI speed, security, cleanup, the articles about the work. Each of these always looks less urgent than the next feature, until it is the reason nothing merges.

**The mechanism.** Every issue belongs to one *lane*, an area of work such as security, CI throughput or one product repository. Each lane has a weight that sets its share of new work. When a slot frees up, the scheduler:

1. draws a lane at random, in proportion to the weights;
2. takes the highest-priority ready issue in that lane;
3. on a tie, takes the newest.

A few kinds of work go ahead of the draw: a red main, a fix that unblocks other work, the demo. Every hour the scheduler reports the lanes that got less than half their share, and why it skipped each ready issue in them.

**The number.** Everything that goes ahead of the draw is capacity the weights never see, and priority numbers drift up. In the week, **951 of 1,903 implementation jobs (50%) carried a priority high enough to skip the lane draw**. In the week to 22 November that share was 37%. When half the work skips the weights, the weights stop steering. A ruling on 1 December made the weights allocate everything below the top band: a starved lane gets its allocation fixed, never a higher priority number.

## Hot-file splits: when every PR touches the same file

**The failure.** At this rate of change a few files are edited by nearly every PR: the scheduler's own main loop, its command-line entry point, the index of a docs folder. Every PR that touches one conflicts with every other PR that touched it and merged first. Each conflict costs a rebase job, a fresh CI run and often another review, and the rebased PR can conflict again before it merges.

**The mechanism.** Four parts, from finding the problem to preventing it:

- **A hot-file finder** counts, every half hour, the files that conflicted on three or more PRs within seven days, and files one split issue for each, worst first.
- **Split by owner, as a move-only change.** Each family of functions moves into its own module, so PRs on different families touch different files. The split changes no behaviour.
- **Shared lines** that every PR edits, such as a long import line or an index list, become one entry per line, a generated file, or a file git merges as a union.
- **File leases.** An agent is refused an edit to a file that another live agent or an open PR holds.

**The number.** The finder has filed **61 split issues across 5 repositories since 17 November**, and 34 are done. The worst file was the scheduler's main loop: **55 PRs conflicted on it in the seven days before its split merged on 22 November, and 4 in the seven days after**. Across the fleet, rebase jobs fell from 889 in the week from 13 November (814 merged PRs) to 248 in the week from 27 November (954). Faster merging, described next, accounts for part of that; the main loop's drop is the split alone.

## The merge train: merging without a person

**The failure.** A merge queue that tests each PR on top of the one ahead of it is safe, but serial. At hundreds of merges a week it becomes the bottleneck, and one slow or flaky PR holds up everything behind it. Review before merge adds to it: a PR waiting for review holds its slot, goes stale, needs a rebase, and each rebase restarts CI.

**The mechanism.** Merge on green, catch a red main fast, and deploy only commits that passed:

- A PR whose own CI is green merges without first being retested on the newest main.
- When main goes red, the cause goes to the front of everything: a fix job, its review, the CI runners and the merge queue.
- If no fix has merged 90 minutes after main went red, the commit that broke it is reverted.
- Deploys only take commits whose CI passed, so a red main never reaches what runs.

The latest step is **fast mode**: a PR merges as soon as CI is green, and the review runs *after* the merge, on the merged head. A defect found there opens a follow-up fix PR at the same priority. It started on the orchestration code's own repository on 30 November, with three guards: an automatic rollback if throughput drops after a deploy, a hold on all other merges while main is red, and a review of every merged head.

Over its first day and a half, compared with the three days before, fast mode gave:

| Measure | Before | Fast mode |
|---|---|---|
| PRs merged per day | 79 | 117 (+48%) |
| Open-to-merge, median | 2.6 h | 1.8 h |
| Agent rounds per merged PR | 4.3 | 2.1 |
| Hours main was red | 11.0 | 3.5 |
| Work-slot occupancy | 49% | 78% |
| Rollbacks | 0 | 0 |

The post-merge reviews found 31 real defects, each fixed by a reviewed follow-up PR: cheaper than making every PR wait. Main was red *less*, because smaller, fresher PRs conflict less. One caveat: part of the gain came from a slot-filling fix made at the same time.

**The number.** The bet behind all of this is that catching and fixing a rare red main costs less than testing every PR in series. In the week to 22 November, main went red 33 times across the repositories, **9 of those spells (27%) were green again within 45 minutes**, and the median spell lasted 109 minutes. In the week to 4 December it went red 41 times, **19 spells (46%) were green within 45 minutes**, and the median spell lasted 49 minutes. The bar set for it, 30 merges in a row in which every red main is back to green within 45 minutes, is not met yet. Most of the remaining time goes before the fix starts: finding the breaking commit, and getting a slot and a runner.

## CI as a capacity problem

**The failure.** Tens of agents can push faster than CI can test. Once that happens, CI is no longer a check you run. It is a shared resource with a queue, and it needs the same treatment as the agent slots: a known capacity, a measured wait, and limits so that one job cannot take it all.

**The mechanism.**

- **Self-hosted runners on Spot machines**, spare cloud VMs at a fraction of the price that can be taken back at any moment. A watchdog starts one when jobs are queued, falls back to other machine types when Spot has no capacity, and stops it after 30 idle minutes. Registrations that outlive their machine are cleaned up.
- **A memory guard** stops a test run before the machine runs out of memory: better to lose one run than the runner.
- **Step budgets**, so a slow step shows up as a slow step instead of just a longer run.
- **A timed-out job is rerun once**, not sent to a fix round. A second timeout on the same commit is.

**The number.** On 22 November, across 258 jobs on one repository's self-hosted runners, **the median job waited 1.8 minutes for a runner, and one in ten waited 14.5 minutes or more**. Most of the long waits were the first job after a quiet spell, waiting for the stopped machine to boot. The main repository's jobs on GitHub-hosted runners waited a median of 1.3 minutes that evening.

## Self-healing: failures the loop fixes itself

**The failure.** At first, a model did the watching. It noticed a stuck job, restarted it, and moved on, and the same stall came back the next day. A model doing bookkeeping also skips a step now and then: one night a single permission prompt stopped every check for seven and a half hours.

**The mechanism.** Watching moved into code, and every repair it makes leaves a trace that feeds the loop:

- **A stalled job is stopped and rethought**, not left to time out: a fresh agent reads what the stalled one did and continues, changes approach, or asks a human.
- **A red run is triaged before it is fixed.** A flaky test is rerun and gets its own issue; only a real failure goes to a fix round, and a fix round on an unchanged failure is held until something changes.
- **A failure that repeats is filed once.** When the same refusal or stall hits three or more PRs, code files one issue for its cause, so the fleet fixes the class instead of retrying each instance.
- **A deploy that cuts throughput is rolled back**, and one that does not is left alone.
- **The coordinator asks the five whys** of each new kind of failure, and the answer becomes an issue for code that prevents it.

**The number.** In the week, the scheduler stopped and rethought **380 stalled jobs**, and code filed **17 issues for failures that had repeated across three or more PRs**. Since 7 November it has filed 18 issues for flaky tests, and 16 of those tests are fixed. Each of those issues is a kind of failure that, once fixed, does not need an agent again.

## What carries over to a human team

Most of this is what any team needs once more people change the code than there are files to share:

- **Decide what to work on with rules, not urgency.** Weighted lanes keep cleanup, security and CI from starving behind features, as long as not everything can be marked urgent.
- **Treat a file that everyone edits as a defect.** Count the conflicts, split by owner, and keep the split move-only.
- **Measure how long main stays red, not how often it goes red.** A short red main is cheap; a long one stops everyone.
- **Treat CI as capacity**, with a measured wait, like any other shared resource.
- **Turn every failure into an issue with a cause**, and fix the class, not the instance.

What is specific to agents is the scale and the cost model. Agents work around the clock and start each task with no memory of the last, so everything has to be written down: in the issue, a ruling, or code. Every agent step costs tokens, which is why the scheduler, the triage and the watching moved into code. A human team should do the same for another reason: the steps that need no judgment are the ones people skip.

## What's next

Fast mode has since been extended to the other repositories under the same guards; the next weeks will show whether merging before review holds up on code that serves a demo. And only one job in four writes new code: moving more of the other three kinds of work from agents into code is the next round.
