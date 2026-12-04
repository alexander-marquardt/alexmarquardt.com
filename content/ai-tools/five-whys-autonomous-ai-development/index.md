---
showtoc: true
title: "Five whys for coding agents: one flaky test, about 500 unpinned clock reads"
date: 2026-12-04
draft: true
slug: five-whys-autonomous-ai-development
tags: ["ai", "agents", "developer-tooling", "claude", "engineering-productivity"]
categories: ["AI-Assisted Development"]
description: "Coding agents fix the mechanism that broke and stop there. Requiring an evidenced chain of five whys, answered by the agent that failed, pushes them to the fix for the whole class. One test that read the real clock led to about 500 other reads of it. Examples, honest limits, and the rule as a prompt you can copy."
---

## One test, and about 500 clock reads like it

On 30 November, the main branch of the code that runs our fleet of coding agents went red at about 11:00 UTC (its CI failed, which holds every merge) and stayed red for about four hours. The cause was one test that read the real clock: when the time crossed a boundary, the test failed. Left alone, it would have failed in the same four hours every day.

The agent's fix for that test was already on its way, and it was correct. By the usual standard, the work was done.

The question that mattered came from the review of the failure, not from the fix. The agent that supervises the others was asked why main had gone red. It went one step further than the fix: the test is fixed, so what stops the next test being written the same way? The answer: nothing refused a test that reads the real clock. I approved filing that as its own work.

That led to a class fix, a change that prevents every failure of the kind rather than this one: time is an input to tests, and a gate (a CI check that refuses a change) now refuses a new test line that reads the real clock without a fixed time. When the gate merged on 30 November, its scan of the tree listed about 500 unpinned real-clock reads in about 180 test modules, each one a place where a test's result could depend on when it ran. Most were harmless; nobody knew which. The gate refused new reads at once, and the old ones were cleared in 13 follow-up pull requests, reaching zero on 2 December.

This class had been filed twice before, on 17 and 18 November, and three times on the day itself. In the four days since the gate merged, it has not happened again; that is too short to prove much.

The one-test fix removed one read. The other 500 or so were found only because someone asked one more why. That chain was short, five one-line steps with no evidence cited, and it would not pass the rule this article describes. But it shows the mechanism: the next why came from something insisting on it, not from the agent that fixed the test.

## The setup

The project is an e-commerce search solution: a main codebase, three sister repositories, and a separate repository for the code that runs the fleet, worked on around the clock by a fleet of coding agents, with the humans on the project setting direction. In October the main repository merged 1,652 pull requests, and the main codebase with its three sister repositories merged about 690 a week, as [the guardrails article](/ai-tools/coding-agents-codebase-under-control/) reported.

Every change follows the same loop. An issue describes the work. An agent picks it up, implements it in its own clone of the repository and opens a pull request. CI runs, a separate reviewer agent reads the change, and it merges. Every failure along the way, from a red build to a stalled pull request, becomes a new issue, and an agent picks that up in turn.

Three parties manage this, each at a different level. The machinery is described in [the orchestration layer article](/ai-tools/coding-agent-fleet-orchestration-layer/); here is the short version:

- **Code decides what runs.** A scheduler assigns issues to a fixed number of slots (agents allowed to run at once), by priority and by weights given to each lane, a stream of work such as one repository. No model is asked what to do next.
- **A coordinator agent watches the fleet.** It notices what is stuck or failing, asks the five whys and files the fixes.
- **A human maintainer sets direction:** the rulings, standing decisions on how the fleet works and what matters most.

This is why the five whys matter here. Nobody watches each failure as it happens. The first explanation an agent gives is usually plausible and often correct as far as it goes, and unless something forces it deeper, that explanation becomes the fix.

Two earlier articles covered [the guardrails](/ai-tools/coding-agents-codebase-under-control/) and [the token cost](/ai-tools/agent-fleet-token-efficiency/). This one is about a single habit the fleet has to be forced into: asking why more than once.

## The trap: a confident fix to one instance

Agents are good at mechanisms. Show one a failure and it will tell you what broke, often correctly, and fix it. The fix makes this occurrence go away, and the agent reports success with full confidence, because it has done what it was asked.

What it has not done is say why the mechanism was there, or why nothing noticed. A fix to one instance leaves the class behind. The same failure comes back elsewhere under a different title, and with nobody watching, nobody connects the two. Without a rule that makes it look, an agent will fix the same class one instance at a time indefinitely.

The remedy is an old idea, the five whys from Toyota's production system, with changes that suit agents.

## The rule as the fleet runs it

Every failure the fleet records (a red main branch, a flaky test, a stalled pull request, a wrong counter) must carry a section headed `### Why chain`, with numbered steps. A gate enforces the shape: it refuses to file a failure issue whose chain is incomplete, and it refuses a pull request that claims to close one.

Each step answers why the step before it happened, and each must do one of two things:

- **Cite evidence a reader can open:** a log line, a commit, a run, a path in the code.
- **Say `hypothesis:`** and name the test that would settle it. The step stays open until it carries a result.

Three more parts matter as much as the evidence.

**The failing agent answers, not the coordinator.** When a worker fails, it is tempting for the coordinating agent to write the chain itself. Its guess, handed to the worker, comes back confirmed: an agent given a hypothesis tends to find support for it. The agent that did the work has the logs, and it is asked the questions, not given the answers.

**The chain ends in a class fix, filed as its own issue.** The last step names the change that would have prevented every failure of this kind, tracked as separate work. A mitigation can land beside it but does not close the question.

**Two steps have to appear, whatever the questions were.** *Why was this not caught?* names the missing test, check or review. *Why was this not prevented?* names the design or process that allowed it. A chain that has neither stops at what broke.

### Why the questions cannot be scripted

It is tempting to write the five questions down: what broke, why did it break, who changed it. That does not work, because each why asks about the previous answer, and the previous answer is not known in advance. A fixed list turns the chain into a form, and an agent will fill in a form.

### Where a chain stops

Five is a floor, not a goal. A chain can end sooner at a cause outside the fleet's control, such as a vendor outage, with evidence. It can also end at the change that prevents the whole class, but only from the fourth step on. A class fix named at step two is usually a fix for this occurrence with a bigger name. The clock class had an example from two weeks earlier: after a 17 November failure, a check was added that refused a test comparing a literal date with the real clock. It was a fix for that occurrence with a bigger name, and the 30 November test, which compared no literal date, passed it. Stop when the answer would have prevented every failure of this kind, not only the one in front of you.

### Why three was not enough

The rule began with three steps. It moved to five after a search engine in the project applied a policy that had been deleted the evening before. The first whys reached the mechanism: the engine held an old copy of its policies, because a refresh signal never arrived, because a write guard dropped it. Stopping there means "fix the guard", and that fix merged the same day.

Asked two more whys, the answer was that invalidation was a second call every writer had to remember, and no test made an outside write and checked that a running engine followed it. The class fix, which I ruled on that morning, put invalidation in the same call that records the change, so no writer can do one and forget the other, dropped any time limit as a backstop, and added a check that fails in development whenever an engine falls behind. That covered every writer, not just the one noticed. In the nine days since, no stale policy has been reported; on 1 December the new check did flag an engine whose vocabularies had fallen behind, and a reload that heals it without a restart is being added. Here too, a person asked the further whys; the five-step rule exists so that agents ask them without being asked.

## Three shorter examples

**A rule that lived in two comments.** A post-merge check failed and passed on rerun. A script copied a file without keeping its modification time, which mattered only when the clock ticked over mid-copy; 72 attempts to reproduce it all passed. Step four found that "keep the timestamp when copying this file" was already known, twice, but lived only as comments in two scripts. The class fix was a test that fails any script making that copy without the timestamp. When it went in, it flagged a fourth script with the same copy.

**When the obvious fix would have been wrong.** A scheduled check kept running out of its time budget. It had been fixed once before, in October, by sizing the budget, and it came back, because the work grew with every merge and nothing printed what a run spent. The class fix removed the repeated work and printed the spend.

**A timeout not raised.** A different check, a week later, timed out at 150 seconds on several branches. The obvious fix was to raise the timeout. The chain showed why that would have been wrong: the work had grown because a sister repository added steps, and that repository never ran our check before merging. A higher timeout would have hidden the next growth too. The fix was a budget derived from the work, and the sister repository now runs the check before it merges.

## Where it falls short

After a repository was renamed, the scheduler read zero merged pull requests where there were 45. Search queries had not followed the rename and returned empty results with no error. The chain led to a class fix, an alert when a search comes back empty while a plain read finds rows, and the class came back twice in the following week through paths the alert did not cover. The fix was partial, and the later chains said so.

Another chain, on a main branch red for over four hours, found three separate defects, one behind the other, and fixed each. Its last step still says the class is open, and it recurred about two weeks later. A good chain can end in "we do not yet know how to prevent this", and that is more useful than a confident wrong answer.

## The numbers, and what they do not show

I counted issues with a why chain in the main codebase and the fleet's own repository, before and after the move from three steps to five on 23 November:

| | Chains | 5+ steps | "Class fix:" line |
|---|---|---|---|
| Before 23 November | 170 | 5% | 1% |
| 23 November to 3 December | 454 | 88% | 51% |

The method: every issue body with a `Why chain` heading, split by creation date, counting the numbered steps under the heading and whether a line or a numbered step starts with "Class fix:" or "Class-Fix:". The 1% is close to zero by construction: the old rule had no class-fix line.

Part of that jump is the rule itself: it now requires five steps and a class-fix line, and a gate that checks a minimum gets the minimum. Under the three-step rule, most chains had exactly three steps. So the table shows that behaviour changed. It does not show that failures fell.

The evidence of effect is in the examples: about 500 unpinned clock reads cleared, a fourth script flagged with the same copy, a time budget that has stayed fixed since. The windows without a recurrence are still short, 1 to 10 days so far. A follow-up with longer windows will come.

## The rule, ready to copy

```text
A failure is anything that had to be redone, rerun or fixed: a red build,
a flaky test, a stalled change, a wrong number.

When you record a failure, add a section "### Why chain" with numbered steps.

- Each step answers why the previous step happened.
- Each step cites evidence I can open (log line, commit, run, file path),
  or says "hypothesis:" and names the test that would settle it.
- At least five steps. The chain may end at step 4 if that step is the
  class fix, or earlier at an external cause (with evidence).
- Unless the chain ends at an external cause, the last step starts with
  "Class fix:" and names the change that would prevent every failure of
  this kind, not only this one. Record it as separate work (an issue,
  a ticket).
- Include one step on why this was not caught (missing test, check,
  review) and one on why it was not prevented (design or process).
- A fix for this instance may land now, but it does not close the class.
- Do not fill in a template: each question follows from the last answer.
- If I suggest a cause, test it before you agree with it.
- If you cannot prevent the class yet, say so in the last step.
```

Give it to the agent that hit the failure, not to the one that is supervising it.

<!--
DRAFT NOTES. Not rendered: the page is draft: true.

Before publishing:
- The companion orchestration-layer article linked in "The setup" must be published first.
- Re-count the before/after table and the no-recurrence windows with longer windows (the follow-up).
- The source list for the figures and examples is kept outside this repository.
-->
