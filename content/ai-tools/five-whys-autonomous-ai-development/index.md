---
showtoc: true
title: "The power of the five whys in agentic engineering"
date: 2026-12-04
draft: true
slug: five-whys-autonomous-ai-development
tags: ["ai", "agents", "developer-tooling", "claude", "engineering-productivity"]
categories: ["AI-Assisted Development"]
description: "Coding agents fix the mechanism that broke and stop there. Requiring an evidenced chain of five whys, answered by the agent that failed, pushes them to the fix for the whole class. One test that read the real clock led to 477 more. Examples, honest limits, and the rule as a prompt you can copy."
---

## One test, and 477 more

A fleet of coding agents on the project I work on fixes failures around the clock, mostly with nobody watching. Two earlier articles covered [the guardrails](/ai-tools/coding-agents-codebase-under-control/) and [the token cost](/ai-tools/agent-fleet-token-efficiency/). This one is about a single habit the fleet has to be forced into: asking why more than once.

Here is the case that convinced me. For days, the main branch of the fleet's own code went red at about the same hour each morning and stayed red for around four hours. The cause was one test that read the real clock: when the time crossed a boundary, the test failed.

An agent had already fixed that test, correctly. By the usual standard, the work was done.

The chain of whys did not stop there. Its fourth step asked a different question: the test is fixed, so why will the next test be written the same way? The answer: nothing refused a test that reads the real clock.

So the fifth step was a class fix: time is an input to tests, and a gate now refuses any test that reads the real clock. When the gate went in, it found 477 real-clock reads in about 170 modules, each one a test that would pass until the clock reached the wrong hour. In the two weeks before, this class of failure had turned main red five times. Since the gate merged on 30 November, it has not happened again.

The one-test fix addressed 1 of 478 problems. The other 477 were found only because the chain went one step further.

## The setup

The project is an e-commerce search solution: one main codebase and three sister repositories, worked on around the clock by a fleet of coding agents, with one human maintainer. In October the main repository merged 1,652 pull requests; across all four, the project merges about 690 a week.

Every change follows the same loop. An issue describes the work. An agent picks it up, implements it in its own clone of the repository and opens a pull request. CI runs, a separate reviewer agent reads the change, and it merges. Every failure along the way, from a red build to a stalled pull request, becomes a new issue, and an agent picks that up in turn.

Three parties manage this, each at a different level:

- **Code decides what runs.** A scheduler assigns issues to a fixed number of slots, by priority and by weights given to each lane of work. No model is asked what to do next.
- **A coordinator agent watches the fleet.** It notices what is stuck or failing, asks the five whys and files the fixes.
- **The maintainer sets direction:** the rulings on how the fleet works and what matters most.

This is why the five whys matter here. Nobody watches each failure as it happens. The first explanation an agent gives is usually plausible and often correct as far as it goes, and unless something forces it deeper, that explanation becomes the fix.

The machinery that runs the loop is described in [the orchestration layer article](/ai-tools/coding-agent-fleet-orchestration-layer/).

## The trap: a confident fix to one instance

Agents are good at mechanisms. Show one a failure and it will tell you what broke, often correctly, and fix it. The fix makes this occurrence go away, and the agent reports success with full confidence, because it has done what it was asked.

What it has not done is say why the mechanism was there, or why nothing noticed. A fix to one instance leaves the class behind. The same failure comes back elsewhere under a different title, and with nobody watching, nobody connects the two. Without a rule that makes it look, an agent will fix the same class one instance at a time indefinitely.

The remedy is an old idea, the five whys from Toyota's production system, with changes that suit agents.

## The rule as the fleet runs it

Every failure the fleet records (a red main branch, a flaky test, a stalled pull request, a wrong counter) must carry a section headed `### Why chain`, with numbered steps. Each step answers why the step before it happened, and each must do one of two things:

- **Cite evidence a reader can open:** a log line, a commit, a run, a path in the code.
- **Say `hypothesis:`** and name the test that would settle it. The step stays open until it carries a result.

Three more parts matter as much as the evidence.

**The failing agent answers, not the coordinator.** When a worker fails, it is tempting for the coordinating agent to write the chain itself. Its guess, handed to the worker, comes back confirmed: an agent given a hypothesis tends to find support for it. The agent that did the work has the logs, and it is asked the questions, not given the answers.

**The chain ends in a class fix, filed as its own issue.** The last step names the change that would have prevented every failure of this kind, tracked as separate work. A mitigation can land beside it but does not close the question.

**Two steps have to appear, whatever the questions were.** *Why was this not caught?* names the missing test, check or review. *Why was this not prevented?* names the design or process that allowed it. A chain that has neither stops at what broke.

A gate enforces the shape. It refuses to file a failure issue whose chain is incomplete, and it refuses a pull request that claims to close one.

### Why the questions cannot be scripted

It is tempting to write the five questions down: what broke, why did it break, who changed it. That does not work, because each why asks about the previous answer, and the previous answer is not known in advance. A fixed list turns the chain into a form, and an agent will fill in a form.

### Where a chain stops

Five is a floor, not a goal. A chain can end sooner at a cause outside the fleet's control, such as a vendor outage, with evidence. It can also end at the change that prevents the whole class, but only from the fourth step on. A class fix named at step two is usually a fix for this occurrence with a bigger name. Stop when the answer would have prevented every failure of this kind, not only the one in front of you.

### Why three was not enough

The rule began with three steps. It moved to five after a search engine in the project applied a policy that had been deleted the evening before. Three whys reached the mechanism: the engine held an old copy of its policies, because a refresh signal never arrived, because a write guard dropped it. Stopping there means "fix the guard", and that fix merged the same day.

Steps four and five went further. Invalidating the cache was a second call that every writer had to remember, and no test made an outside write and checked that a running engine followed it. The class fix put invalidation in the same call that records the change, so no writer can do one and forget the other, and added a check that fails in development whenever an engine falls behind. That covered three stale writes from that evening, not just the one noticed, and no stale-cache failure has been filed since.

## Two shorter examples

**A test that caught the next failure before it happened.** A post-merge check failed and passed on rerun. A script copied a file without keeping its modification time, which mattered only when the clock ticked over mid-copy; 72 earlier runs had passed. Step four found that "keep the timestamp when copying this file" was already known, twice, but lived only as comments in two scripts. The class fix was a test that fails any script making that copy without the timestamp. When it went in, it caught a fourth script that had not yet failed.

**When the obvious fix would have been wrong.** A scheduled check kept running out of its time budget. It had been fixed once before, in October, by sizing the budget, and it came back, because the work grew with every merge and nothing printed what a run spent. The class fix removed the repeated work and printed the spend.

A different check, a week later, timed out at 150 seconds on several branches. The obvious fix was to raise the timeout. The chain showed why that would have been wrong: the work had grown because a sister repository added steps, and that repository never ran our check before merging. A higher timeout would have hidden the next growth too. The fix was a budget derived from the work, and the sister repository now runs the check before it merges.

## Where it falls short

Five whys is not magic, and some chains show that.

After a repository was renamed, the scheduler read zero merged pull requests where there were 45. Search queries had not followed the rename and returned empty results with no error. The chain led to a class fix, an alert when a search comes back empty while a plain read finds rows, and the class came back twice in the following week through paths the alert did not cover. The fix was partial, and the later chains said so.

Another chain, on a main branch red for over four hours, overturned three wrong explanations one after another, each with evidence. Its last step still says the class is open, and it has recurred since. A good chain can end in "we do not yet know how to prevent this", and that is more useful than a confident wrong answer.

## The numbers, and what they do not show

I counted issues with a why chain in the fleet's two main repositories, before and after the move from three steps to five on 23 November:

| | Chains | 5+ steps | Name a class fix |
|---|---|---|---|
| Before 23 November | 171 | 20% | 2% |
| From 23 November | 474 | 89% | 71% |

Part of that jump is the rule itself: it now requires five steps and a class-fix line, and a gate that checks a minimum gets the minimum. Under the three-step rule, most chains had exactly three steps. So the table shows that behaviour changed. It does not show that failures fell.

The evidence of effect is in the examples: 477 latent clock reads removed, a fourth script caught before it failed, a budget that had come back staying fixed. The windows without a recurrence are still short, 3 to 10 days so far. A follow-up with longer windows will come.

## The rule, ready to copy

```text
When you record a failure, add a section "### Why chain" with numbered steps.

- Each step answers why the previous step happened.
- Each step cites evidence I can open (log line, commit, run, file path),
  or says "hypothesis:" and names the test that would settle it.
- At least five steps. Stop earlier only at an external cause (with
  evidence) or, from step 4 on, at a class fix.
- Include one step on why this was not caught (missing test, check,
  review) and one on why it was not prevented (design or process).
- End with "Class fix:", the change that would prevent every failure of
  this kind, not only this one. File it as a separate issue.
- A fix for this instance may land now, but it does not close the class.
- Do not fill in a template: each question follows from the last answer.
- If you cannot prevent the class yet, say so in the last step.
```

Give it to the agent that hit the failure, not to the one that is supervising it.

<!--
DRAFT NOTES (alexander-marquardt/alexmarquardt.com#37). Not rendered: the page is draft: true.

Before publishing:
- Related unpublished posts: the orchestration layer (PR #36, issue #35) is linked in "The setup" and must be
  published first; deadlocks (issue #28) may get a link once published.
- Re-count the before/after table and the no-recurrence windows with longer windows (the follow-up).

Sources (private repos; not linked in the text):
- Clock class: agent-ops#3785; gate agent-ops#3793 merged 2026-11-30; prior failures #2014, #2323, #3759/#3763/#3765.
- Stale cache (3 -> 5 steps): prism#16676; class fix prism#16719, #16793, #16843, #16856.
- Stale receipt: prism#16765, class test prism#16768.
- Time budget: prism#16811 (earlier #12724, later #17112), class fix prism#17147.
- 150 s timeout: prism#17249, fixes prism#17260, #17287, #17250.
- Renamed-repo zero: agent-ops#3638, fixes #3654, #3663; recurred #3689, #4409.
- Overturned explanations: agent-ops#1731, recurred #3378.
- Before/after table: 645 issue bodies with a "### Why chain" heading, split at 2026-11-23; "names a class fix"
  is a heuristic match on the class-fix line.
-->
