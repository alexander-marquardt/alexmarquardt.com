---
showtoc: true
title: "Up to fourteen coding agents, seven repositories: the orchestration layer"
date: 2026-12-04
draft: true
slug: coding-agent-fleet-orchestration-layer
tags: ["ai", "agents", "developer-tooling", "claude", "engineering-productivity"]
categories: ["AI-Assisted Development"]
description: "The machinery that lets a fleet of coding agents, up to fourteen at a time, work on the same repositories at once: a development loop in which every failure becomes an issue, a scheduler in code that hands out the work, and the parts each added after a failure at scale: lanes, hot-file splits, a merge train, CI run as a capacity problem, self-healing, and changing the orchestrator itself. Each part comes with one measured number, and the article ends on where the value of such a fleet lies."
---

In one week in November, 55 pull requests conflicted on the same file. Each conflict cost a rebase, a fresh CI run and often another review, and the rebased PR could conflict again before it merged. Nobody had done anything wrong: about ten coding agents were working at once on average that week, and they shared that file. This article is about the machinery that lets a fleet of agents work on the same repositories without trampling each other.

The repositories are an e-commerce search solution, its data and demo repositories, the orchestration code itself, and the repository of this blog, which took a few jobs and no merges in the week; the agents are Claude Code sessions. Almost every part of the machinery exists because a specific failure happened at scale, one any team hits once many people change the same few files at once. After a description of the loop as a whole, each part except the short one on CI is laid out the same way: the failure that made it necessary, the mechanism that answers it, and one number from the fleet's own records, reported as it is.

Unless a section says otherwise, the numbers cover the seven days from 27 November to 4 December 2026. In that week about 1,170 pull requests merged across the repositories (GitHub's merge history, 27 November 00:00 UTC to 4 December 00:00 UTC). Most of the work was on the machinery itself: **about 690 of those merges (59%) and about half of the agent jobs were on the orchestration code's own repository**, the most active of the seven. The rest, about 480 merges, went to the product (about 230) and its data and demo repositories (about 250). The fleet has fourteen slots, each one agent allowed to run at a time; over the week it averaged about eight running agents, and all fourteen slots were in use about 1% of the time.

Two earlier articles covered [the guardrails that keep a codebase sound at 1,600 merged PRs a month](/ai-tools/coding-agents-codebase-under-control/) and [how the same work came to cost a third of the tokens](/ai-tools/agent-fleet-token-efficiency/).

<!-- Deadlocks link: unhide once the deadlocks article is published, and point it at its URL.
Deadlocks, where work waits on other work and nothing moves, get [an article of their own](/ai-tools/DEADLOCKS-SLUG/), so they are only mentioned here.
-->

## The development loop

Every change, whatever its size, goes through the same loop:

1. **An issue.** All work starts as a GitHub issue that says what is wrong or wanted and when it counts as done.
2. **An agent implements it in its own clone**, never a shared checkout, from a brief a script renders from the issue. It writes the change and its tests, and stops after this one task.
3. **A pull request**, opened from the agent's result by code.
4. **CI** runs the tests and the repository's own checks. A red run is triaged before anything is fixed.
5. **A reviewer agent**, told to look for reasons *not* to merge, reads the PR at its latest commit. A defect sends the PR back to an implementing agent for a *fix round*.
6. **Merge**, without a person pressing a button.

**The loop is run by code, not by a model.** A scheduler, plain Python over one SQLite table of jobs, ends the jobs whose processes have exited, picks new work by fixed rules, and starts an agent for each free slot: today there are ten work slots and four review slots. A rule in code makes the same choice from the same state every time, can be tested on fixed data, and spends no tokens; the [token article](/ai-tools/agent-fleet-token-efficiency/) showed what that did to cost.

What code cannot decide goes to **a coordinator agent**, which finds the cause of whatever is stuck or keeps failing, and to **the maintainers**, who set the direction and make the rulings: short written decisions on how much of the fleet each area gets and how it works. Failures enter the same loop as features: a red main (the main branch failing its tests), a flaky test or a stalled job becomes an issue.

<!-- Self-improvement link: unhide once the self-improvement article is published, and point it at its URL.
How that lets the fleet repair and re-tune its own machinery is the subject of [an article of its own](/ai-tools/SELF-IMPROVEMENT-SLUG/).
-->

<!-- Five-whys link: unhide once the five-whys article is published, and point it at its URL.
How the coordinator runs the five whys is the subject of [a companion article](/ai-tools/FIVE-WHYS-SLUG/).
-->

**The number.** In the week, the scheduler started **7,725 agent jobs**:

| Job kind | Started |
|---|---|
| Reviews | 2,125 |
| Implementations | 1,903 |
| Fix rounds | 1,831 |
| Triage of failures and stuck issues | 567 |
| Rethinks of stalled jobs (a fresh agent decides what to do with a stuck one) | 380 |
| Rebases | 248 |
| Split jobs for hot files | 82 |
| Other bookkeeping jobs | 589 |

That is between six and seven agent jobs per merged PR, and only one in four starts a new change. Choosing and launching them cost no model tokens; deciding what to do with a failed or stuck one still does (the triage and rethink rows).

## Lanes and weights: what to work on next

**The failure.** This one was expected rather than measured. A single queue ordered by "most important first" lets features crowd out everything else: CI speed, security, cleanup, the articles about the work. Each of these always looks less urgent than the next feature, until it is the reason nothing merges.

**The mechanism.** Every issue belongs to one *lane*, an area of work such as security, CI throughput or one product repository. Each lane has a weight that sets its share of new work. When a slot frees up, the scheduler:

1. draws a lane at random, in proportion to the weights;
2. takes the highest-priority ready issue in that lane;
3. on a tie, takes the newest.

A few kinds of work go ahead of the draw: a red main, a fix that unblocks other work, work a scheduled demo depends on. Every hour the scheduler reports the lanes that got less than half their share, and why it skipped each ready issue in them.

**The number.** Everything that goes ahead of the draw is capacity the weights never see, and priority numbers drift up. The scheduler's allocation record starts on 28 November. Of the **1,765 implementation jobs it holds up to 4 December, only 381 (22%) were chosen by the plain lane draw**; the other 78% went around it. Of the jobs, 840 (48%) were at the highest priority level; continuations, emergencies and hand-started work, some of it at that level too, make up the rest. When most of the work skips the weights, the weights stop steering: this part did not work as built. A ruling on 1 December restricted the bypass to the highest priority level, and a starved lane now gets its allocation fixed, never a higher priority number. It is too recent to have a number.

The share itself can also be measured wrongly. On 10 December, after the week measured here, a lane with a target of 20% and 13 issues ready got none of 24 picks in 11 hours. The scheduler read each lane's share over a fixed window of about 34 hours, and a burst of work from before the lane's weight was raised was still inside it. The first fix was a share that fades, the idea behind a Unix load average: an hour of work counts half as much three hours later, and the fade is the same for every lane, because fading by weight would bias the split.

## Hot-file splits: when every PR touches the same file

**The failure.** At this rate of change a few files are edited by nearly every PR: the scheduler's own main loop, its command-line entry point, the index of a docs folder. Every PR that touches one conflicts with every other PR that touched it and merged first. Each conflict costs a rebase job, a fresh CI run and often another review, and the rebased PR can conflict again before it merges.

**The mechanism.** Three parts, from finding the problem to preventing it:

- **A hot-file finder** counts, every half hour, the files that conflicted on three or more PRs within seven days, and files one split issue for each, worst first.
- **Split by owner, as a move-only change.** Each family of functions moves into its own module, so PRs on different families touch different files. The split changes no behaviour.
- **File leases.** An agent is refused an edit to a file that another live agent or an open PR holds.

**The number.** The finder has filed **61 split issues across 5 repositories since 17 November**, and 34 are done. The worst file was the scheduler's main loop: **55 PRs conflicted on it in the seven days before its split merged on 22 November, and 4 in the seven days after**. The week is not a clean before and after: work on that repository slowed for the three days before the split, and conflicts on the file had already fallen to about one a day. The better evidence is what came next. From 25 to 28 November the repository merged more PRs a day than before the split, and the file conflicted on about one PR a day, where it had conflicted on 15 to 30. Across the fleet, rebase jobs fell from 889 in the week from 13 November (about 870 merged PRs) to 248 in the week from 27 November (about 1,170): from about one rebase per merged PR to about one in five. Faster merging, described next, accounts for part of that. The main loop's drop came in the week of its split, eight days before fast mode started, so faster merging does not explain it.

## The merge train: merging without a person

**The failure.** A merge train (a queue in which code merges PRs one after another) that tests each PR on top of the one ahead of it is safe, but serial. At hundreds of merges a week it becomes the bottleneck, and one slow or flaky PR holds up everything behind it. Review before merge adds to it: a PR waiting for review holds its slot, goes stale, needs a rebase, and each rebase restarts CI.

**The mechanism.** Merge on green, catch a red main fast, and deploy only commits that passed:

- A PR whose own CI is green merges without first being retested on the newest main.
- When main goes red, the cause goes to the front of everything: a fix job, its review, the CI runners and the merge train.
- If no fix has merged 90 minutes after main went red, the commit that broke it is reverted.
- Deploys only take commits whose CI passed, so a red main never reaches what runs.

The latest step is **fast mode**: a PR merges as soon as CI is green, and the review runs *after* the merge, on the commit that was merged. A defect found there opens a follow-up fix PR at the same priority. It started at 17:00 UTC on 30 November on the orchestration code's own repository, and its guards were finished while it ran rather than before. On the first day a deploy cut slot use for several hours and nothing noticed, so by the next morning a deploy that cuts slot use rolls itself back. A hold on all other merges while main is red was in place from the start; the review of every merged commit, with each finding turned into a fix job, was complete on 2 December. From 2 December fast mode ran on every repository.

On the orchestration code's repository, over the first three and a half days of fast mode against the three days before (per day or per PR, so the different lengths compare):

| Measure | Before | Fast mode |
|---|---|---|
| PRs merged per day | 79 | 108 |
| Open-to-merge, median | 2.6 h | 1.5 h |
| Implementation and fix jobs per merged PR (reviews not counted) | 3.1 | 2.2 |
| Hours main was red, per day | 4.3 | 1.7 |
| Deploys rolled back | 0 | 1 |

The post-merge reviews raised 55 findings on 389 merges: 40 were real defects, each fixed by a reviewed follow-up PR, 3 were not defects, and 12 were overtaken when their issue closed first. That is about one merged PR in ten needing a follow-up, cheaper than making all ten wait. Main was red less, not more; the likely reason is that a PR merged within two hours has had less time to go stale. Read the first row with care. Over the same days a slot-filling fix and a larger share of the slots raised work-slot occupancy from 49% to 80%, a bigger rise than the rise in merges, so the extra merges per day cannot be credited to fast mode. What fast mode itself changed is the time from open to merge and the hours main was red. The jobs per PR fell too, but part of that is counting: a defect that used to be a fix round on the same PR is now a follow-up PR of its own. Three and a half days is also short. The three days before were also a Friday evening to a Monday evening, so the two windows differ in more than fast mode. A red spell that crosses the edge of a window counts only for the part inside it.

**The number.** The bet behind all of this is that catching and fixing a rare red main costs less than testing every PR in series. In the week to 22 November, main went red 33 times across the repositories, **9 of those spells (27%) were green again within 45 minutes**, and the median spell lasted 109 minutes. In the week to 4 December it went red 41 times, **19 spells (46%) were green within 45 minutes**, and the median spell lasted 49 minutes. The bar set for it, 30 merges in a row in which every red main is back to green within 45 minutes, is not met yet. Most of the remaining time goes before the fix starts: finding the breaking commit, and getting a slot and a runner.

## CI as a capacity problem

This is the part with the least evidence so far, so it gets one paragraph. Once agents push faster than CI can test, CI is no longer a check you run but a shared resource with a queue, and it gets the same treatment as the agent slots: self-hosted runners on Spot machines (spare cloud VMs at a fraction of the price that can be taken back at any moment), which a watchdog starts when jobs queue and stops after 30 idle minutes; a memory guard that stops a test run before it takes the runner down; and a timed-out job rerun once rather than sent to a fix round. The one measurement so far is from outside this article's week: on the evening of 22 November, across 258 jobs on one repository's self-hosted runners, **the median job waited 1.8 minutes for a runner, and one in ten waited 14.5 minutes or more**, mostly the first job after a quiet spell waiting for a stopped machine to boot.

## Self-healing: failures the loop fixes itself

**The failure.** At first, a model did the watching. It noticed a stuck job, restarted it, and moved on, and the same stall came back the next day. A model doing bookkeeping also skips a step now and then: one night a single permission prompt stopped every check for seven and a half hours.

**The mechanism.** Watching moved into code, and every repair it makes leaves a trace that feeds the loop:

- **A stalled job is stopped and rethought**, not left to time out: a fresh agent reads what the stalled one did and continues, changes approach, or asks a human.
- **A red run is triaged before it is fixed.** A flaky test is rerun and gets its own issue; only a real failure goes to a fix round, and a fix round on an unchanged failure is held until something changes.
- **A failure that repeats is filed once.** When the same refusal or stall hits three or more PRs, code files one issue for its cause, so the fleet fixes the class instead of retrying each instance.
- **A deploy that cuts throughput is rolled back**, and one that does not is left alone.
- **The coordinator asks the five whys** of each new kind of failure, and the answer becomes an issue for code that prevents it.

**The number.** In the week, the scheduler stopped and rethought **380 stalled jobs**, and code tied the failures that kept repeating across PRs to **about 17 issues, one per cause**. Since 7 November it has filed 18 issues for flaky tests, and 16 of those tests are fixed. Each of those issues, once fixed, removes one kind of failure from the agents' workload.

## Changing the orchestrator without breaking it

**The failure.** A bad change to the product breaks the product. A bad change to the scheduler breaks the thing that would merge and deploy the fix. With more than half of the week's merges on the orchestration code, that is a daily risk, and tests do not remove it. On 27 November a new cleanup step passed its tests, which always handed it the current time. The live loop hands it nothing and expects the step to read the clock, so it failed on every pass.

**The mechanism.** Each check assumes that the one before it missed something:

- **Before the push**, an agent runs a precheck that applies the repository's own gates to its change, so a refusal reaches the agent while it can still fix it.
- **After a deploy**, a self-check runs the scheduler's main steps once against a copy of its state, with every write outside that copy refused. It then watches the live loop for steps that fail and for merges that stop.
- **If a check fails, the deploy is rolled back** to the last good commit, without a person. The program that does it runs from its own copy of the code, so it still works when the new scheduler cannot start.
- **A drill proves it.** On 21 November a planted failure was deployed on purpose, and it was rolled back.

**The number.** In the week, **231 deploys were judged and 2 were rolled back: one rightly, one wrongly**. The right one was the cleanup step, caught within minutes, though nine good merges that shipped with it came off too. In the wrong one, merges had stopped during a GitHub incident and a hold on a red main, before the deploy that was blamed for it. That is the one rollback in the fast-mode table above. An automatic rollback needs the same doubt as any other check: it has to ask whether the trouble began before the change.

## Where the value of a fleet like this lies

Not in the number of merged PRs. Many of those PRs are small, and some are churn. In December a vulnerability scanner reported 12 problems in third-party packages that had no published fix, and the fleet answered with 16 PRs, rebasing on each other, for something no PR could solve. What ended it was a rule: such a finding blocks a release to a client, not the day's work.

The value is in three other places:

- **Knowing where it breaks.** How to share out the work, gate it, merge it and recover, and how each of those fails at this scale, is something few teams have had to learn yet. Any team that runs many agents in parallel will meet the same problems.
- **Leverage on the product.** The maintainers can take on a product broader than they could build by hand, because their time goes into direction and rulings.
- **The failures, written down.** The parts that did not work as built, the weights that stopped steering and the rollback that blamed the wrong deploy, are the ones another team can use most.

One more from December belongs on that list. An issue said that the maintainer had to approve its test results before the merge. The PR went green and merged, because nothing read that line, and the question went unseen for 26 hours. The fix is a hold that code enforces. A rule that lives only in a model's memory fails silently: make it code, or make it expire.

**The number.** The measure that decides whether this is worth it is product capability shipped per unit of spend, and within it the share the machine spends on maintaining itself. In the week, **46% of the spend on agent jobs went to the orchestration code's own repository**. The aim is 10 to 15%, with the product lanes getting the shares they were given. It is not there yet.

## What carries over to a human team

Most of this is what any team needs once many people change the same few files:

- **Decide what to work on with rules, not urgency.** Weighted lanes keep cleanup, security and CI from starving behind features, as long as not everything can be marked urgent.
- **Treat a file that everyone edits as a defect.** Count the conflicts, split by owner, and keep the split move-only.
- **Measure how long main stays red, not how often it goes red.** A short red main is cheap; a long one stops everyone.
- **Treat CI as capacity**, with a measured wait, like any other shared resource.
- **Turn every failure into an issue with a cause**, and fix the class, not the instance.

What is specific to agents is the scale and the cost model. Agents work around the clock and start each task with no memory of the last, so everything has to be written down: in the issue, a ruling, or code. Triage is next: about one job in five is triage, a rethink of a stalled job or bookkeeping, and that is the share code can still take over. Whether merging before review holds up on the repositories that serve a demo is the other open question.

Every agent step costs tokens, which is why choosing the work, starting it and watching it moved into code. A human team should move the same steps into code for another reason: the steps that need no judgment are the ones people skip.
