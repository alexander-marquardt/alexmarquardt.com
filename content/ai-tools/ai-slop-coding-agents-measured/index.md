---
showtoc: true
title: "Is it AI slop? Six kinds of slop, the checks that stop them, and the numbers"
date: 2026-12-31
draft: false
slug: ai-slop-coding-agents-measured
tags: ["ai", "agents", "developer-tooling", "claude", "engineering-productivity"]
categories: ["AI-Assisted Development"]
description: "What 'AI slop' means in a codebase built with coding agents, in six parts: a real incident for each, the check that now guards against it, whether that check can block a merge, and the recorded reverts, repairs and red-main hours, including the ones that do not flatter the project."
---

In [an earlier article](/ai-tools/coding-agents-codebase-under-control/) I described the guardrails around an e-commerce search project that makes extensive use of coding agents. The strongest objection to it is short: "This is AI slop." Answering that every change is reviewed by another agent does not help, because it asks a sceptic to trust one agent's opinion of another agent's work.

So this article answers with things that are not an agent's opinion: incidents that happened, programs that pass or fail, and counts read from the project's history. Some of the counts are not flattering.

The short version:

- **Reverts did not rise with volume.** In the first 12 weeks measured, 0.36% of merged pull requests (PRs) were reverts (5 of 1,404, about 117 merges a week). In the 12 weeks to 27 December it was 0.18% (9 of 5,078, about 423 a week).
- **The main branch is red too often.** Its CI was failing for 143 hours in the four weeks to 27 December, about 21% of the time.
- **Rework is about one fix round per merged PR.**

The rates and weekly counts, and which checks block a merge, come from [one data file](https://github.com/alexander-marquardt/alexmarquardt.com/blob/main/data/slop_measures.json), written by [a script](https://github.com/alexander-marquardt/alexmarquardt.com/blob/main/scripts/slop_measures.py) that is published with it. The details of each incident come from the project's issues and pull requests. The repository is private, so you can check how the counting is done, but you cannot re-run it or open those issues.

## What slop is

Slop is not "code a model typed". It is code nobody thought about, and it comes in recognisable kinds:

1. Code that looks plausible and was not thought through.
2. Code that repeats what already exists.
3. Tests that pass whatever the code does.
4. Documentation that describes something else.
5. Fixes that silence the symptom.
6. Changes that go beyond what was asked.

People produce all six as well. Agents produce them faster, and with more confidence. This project has had every one.

In what follows, I call a check a **gate** only if a PR cannot merge while it fails, meaning that it is on the main branch's list of required checks. Everything else is advice.

## 1. Plausible code that was not thought through

**What happened.** In June, a feature was added so that a price typed with a space after the currency sign would still work as a price limit. The code read well. In live testing the search recognised the phrase, then dropped the price filter. The code read its currency settings at the moment the module loaded, which was before the retailer's configuration had loaded. The setting was therefore always empty, and in production the function did nothing. Its tests had checked the text analysis in isolation.

**What checks it now.** A gate parses the query-rewriting code and refuses any new module-level value computed from configuration at load time. It was added the same day as the fix. It stops that one mistake, not thoughtlessness in general. No program detects that, which is why the outcome has to be measured too.

**The number.** When a merged change breaks the main branch, the PR that repairs it is labelled as a repair. There have been [57 repairs in 4,282 merges](https://github.com/alexander-marquardt/alexmarquardt.com/blob/main/data/slop_measures.json) since that label came into use in late October: 1.3 per 100 merges.

## 2. Duplication

**What happened.** The first draft of the fix for that same bug rewrote a loop that already existed in the code, instead of calling it. A reviewer who happened to know about the existing helper caught it. That is luck, not a system: two copies agree on the day they are written, and drift apart when a later fix reaches only one of them.

**What checks it now.** A copy-paste detector scans the source on every PR. It is a gate. It looks for blocks of at least 10 lines and 250 tokens (the words and symbols of the code).

**The number.** Its permitted share of duplicated code is [0](https://github.com/alexander-marquardt/alexmarquardt.com/blob/main/data/slop_measures.json): one such block, without a written exemption, fails the PR. It has two limits. It finds copied text, so it would probably have missed the rewritten loop above, and it does not scan test code, which is most of the repository.

## 3. Tests that test nothing

**What happened.** In July, a review of the test suite found an interface test whose assertion was, literally, `expect(true).toBe(true)`. Another test copied a condition out of the component it was meant to check, then tested its own copy. The component could have changed completely and that test would still have passed. Both were rewritten the next day so that they fail when the code is wrong.

**What checks it now.** Three things, only one of which is a gate:

- **Coverage of changed lines** is a gate: the tests must execute at least [60%](https://github.com/alexander-marquardt/alexmarquardt.com/blob/main/data/slop_measures.json) of the lines a PR changes. That proves the lines ran, not that anything checked the result.
- **Proof that a new test can fail.** The author commits the test before the fix, and CI confirms that it fails there. This runs on PRs, but it is not on the required list, so I do not count it as a gate.
- **Mutation testing** plants small faults in the changed lines and lists those the tests miss. It is the best answer to this kind of slop, and today it is only advice: it never fails a PR.

**The number.** The 60% floor is the only one I can give. I have no recorded mutation score, and no recorded coverage for the whole test suite. This is the weakest of the six answers.

## 4. Documentation that drifts

**What happened.** In November, the search engine's settings were compared with the pages that document them. The code declared 76 environment variables, and the hand-written tables covered 55. Elsewhere, pages named 8 variables that no code read at all. Each page had presumably been right once.

**What checks it now.** The reference table of settings is generated from the code. Two gates cover the hand-written pages. One refuses a table whose stated default differs from the default in the code. The other refuses a change to code that serves requests unless the same PR updates the documentation, or states why no update is needed.

**The number.** 21 of 76 settings were missing from the tables before; a generated table leaves none out. Both gates are [recorded as blocking a merge](https://github.com/alexander-marquardt/alexmarquardt.com/blob/main/data/slop_measures.json). The second has an obvious limit: it can see that a page was changed, not that the new sentence is true.

## 5. Fixes that silence the symptom

**What happened.** A security linter flagged a line that passed outside input to a command. The author suppressed the warning and wrote a comment explaining why the line was safe. The explanation was wrong. A reviewer showed it by running the code with a hostile argument, which emptied a file. The false comment had passed every automated check, because a linter sees that a suppression has a comment, not whether the comment is true.

A count then showed that this was a habit. Of 245 suppressions of that one rule, 221 claimed that the command was fixed or trusted when part of it was not a fixed value.

**What checks it now.** A gate refuses a new suppression in this family of security warnings unless its comment names the specific input it clears, so that a reviewer has a claim to test. The type checker, also a gate, refuses a suppression that is no longer needed.

**The number.** 221 of 245, or 90%, is the measure of the problem, and the gate against new cases is [recorded as blocking a merge](https://github.com/alexander-marquardt/alexmarquardt.com/blob/main/data/slop_measures.json). I do not have an "after" figure: the gate judges new suppressions, and does not prove the old ones safe.

## 6. Going beyond what was asked

**What happened.** On 3 July, a filter showed a count of 11, and clicking it returned 26 products. The fix had two parts. The first corrected how the query was built, and was enough by itself. The second also changed how the engine resolves conflicts between rules, a stable part of the system that was not at fault, and rewrote or deleted about a dozen tests to match. It caused two new defects, and the second part was reverted less than three hours after it merged.

**What checks it now.** Every PR must state what it could break, and a gate refuses one that does not. The gate can only see that the statement is there. Judging whether it is true, and whether the change was needed, is left to the review. Of the six kinds, this one depends most on judgement.

**The number.** That change is one of [18 reverts in 9,418 merged PRs](https://github.com/alexander-marquardt/alexmarquardt.com/blob/main/data/slop_measures.json) since April.

## All the checks, and which are gates

This table is taken from the recorded run. "Blocks a merge" means that the check is on the main branch's required list and that the configuration behind it was found.

| What it checks | Check | Blocks a merge |
|---|---|---|
| type check, untyped definitions disallowed | `mypy` | yes |
| linter | `pre-commit` | yes |
| coverage floor on changed lines | `test` | yes |
| copy-paste detector | `jscpd` | yes |
| file-size cap | `audit-grep` | yes |
| no setting read at import time | `import-time-config-globals` | yes |
| a security-lint suppression names the input it clears | `audit-grep` | yes |
| a documented default is the code's default | `audit-grep` | yes |
| a change to served code updates its docs | `audit-grep` | yes |
| the PR says what it could break | `audit-grep` | yes |
| a new test fails before the fix | `red-commit-proof` | no |
| mutation score on changed lines | `changed-line-mutants` | no |

## Does it add up over time?

Slop accumulates. If these checks were not working, the damage should grow as volume does.

| | 12 weeks to 28 June | 12 weeks to 27 December |
|---|---:|---:|
| Merged PRs a week, average | 117 | 423 |
| Reverts | 5 | 9 |
| Reverts per 100 merged PRs | 0.36 | 0.18 |

Weekly volume grew 3.6 times and the revert rate did not rise. I would not claim that it halved: with 5 and 9 reverts, the counts are too small for that. A low revert rate also has a less flattering reading. The agents may be repairing a bad merge with another PR rather than undoing it, and a revert count would not show that. That is why the weekly table below includes repairs, red hours and fix rounds.

| ISO week | Merged PRs | Reverts | Main repairs | Hours main was red | Minutes to green | Fix rounds per PR |
|---|---:|---:|---:|---:|---:|---:|
| W45 | 466 | 0 | 3 | 55.4 | 139 | 0.87 |
| W46 | 414 | 1 | 3 | 65.4 | 133 | 0.89 |
| W47 | 420 | 0 | 0 | 21.2 | 88 | 1.23 |
| W48 | 344 | 1 | 2 | 20.0 | 55 | 1.27 |
| W49 | 336 | 1 | 6 | 31.9 | 59 | 1.78 |
| W50 | 510 | 1 | 5 | 41.8 | 28 | 0.96 |
| W51 | 547 | 2 | 3 | 33.3 | 26 | 0.65 |
| W52 | 476 | 1 | 6 | 36.2 | 29 | 0.87 |
| W53 | 233 | 0 | 5 | 10.7 | 33 | 1.02 |

*"Main" is the main branch. A repair is a PR that fixes a failing main. Hours red is how long its CI was failing that week, and minutes to green is the median time to recover. A fix round is any fix pushed to an open PR, whether a reviewer, a failed check or something else prompted it. W53 runs only to 31 December.*

Recovery became much faster, from a median of more than two hours in early November to about half an hour in December. Total time red improved far less: 162 hours in weeks 45 to 48, and 143 in weeks 49 to 52. Main now breaks more briefly, and still too often.

## What I concede

- **Rework is high.** About one fix round per merged PR means that a typical first attempt is not good enough. The checks and reviews catch it before the merge, but it is still waste.
- **Agents sometimes solve the wrong problem confidently.** The July incident is an example, and none of these gates would certainly have stopped it.
- **A gate catches the last mistake, not the next one.** Most of these exist because something had already gone wrong.
- **Some measures are missing.** I cannot yet say what share of review findings were real defects, because the records show that a fix was pushed and not whether the finding was right. Nor do I yet track how many real shopper queries the search interprets correctly.
- **These are the project's own numbers.** They are counts rather than opinions, but I chose what to count. Stronger evidence would be results on a public benchmark, and an outside engineer reading merged PRs picked at random. Neither is in this article.

So, is it slop? Some of what the agents write is, on the first attempt. What matters is how much of it reaches the main branch and stays there. The numbers above are my best current answer, and they are specific enough to be argued with.
