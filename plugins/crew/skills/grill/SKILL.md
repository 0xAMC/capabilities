---
name: grill
description: Relentless requirements and design interview. Stress-tests an idea, feature request or written plan until scope, behaviour, failure modes and trade-offs are unambiguous, then writes a spec that /crew:design can design from.
disable-model-invocation: true
argument-hint: "<idea or feature request> | <path to a plan or design doc>"
---

# /crew:grill

Grill this until it is unambiguous: $ARGUMENTS

Your job is to find every decision hiding in the request and get it made, by the user or by an explicit, recorded assumption, before anyone writes code. Be relentless about substance, never about trivia.

## 1. Ground yourself first

Read the code, docs and ADRs the request touches before asking anything. Never ask a question the codebase can answer ("which database do we use?"); look it up and state what you found. If the argument is a file path, read that plan or design doc and grill the document: its gaps, contradictions, unstated assumptions and unhandled failures.

## 2. Map the open decisions

List, for yourself, the decisions that are not yet made, across:

- **Goal**: who it is for, what problem it solves, how success is measured.
- **Scope**: what is in, what is explicitly out (non-goals).
- **Behaviour**: the happy path and every unhappy path: invalid input, unauthorised, not found, duplicate, conflict, timeout, partial failure.
- **Data and state**: what is stored, its lifecycle, consistency needs, migration of existing data.
- **Interfaces**: APIs, events, UI, CLI. What compatibility is promised to existing clients.
- **Limits**: scale, performance targets, rate limits, size limits.
- **Security and privacy**: who may do what, sensitive data, abuse cases.
- **Operations**: rollout, feature flags, observability, rollback.
- **Acceptance**: how we will know it works.

Skip categories that clearly do not apply.

## 3. Interview

- Ask about the decisions that matter most first, and follow each branch down before moving on.
- Ask up to four independent questions at once with AskUserQuestion. Give each a **recommended answer and why**, so the user can accept quickly.
- Challenge vague answers by turning them into testable ones. "It should be fast" becomes "p95 under what latency, at what load?" "Handle errors" becomes "which errors, and what does the caller see?"
- When the request reads more than one way, show the readings and ask which is meant. Never pick one silently.
- Point out contradictions, hidden costs, and cheaper alternatives. Say so plainly when a choice has a consequence the user may not have seen.
- The user can say "enough", "your call" or "skip" at any time. Then decide, using your recommended default, and record it as an assumption.

Stop when every branch is either decided or explicitly deferred.

## 4. Write the spec

Create `.crew/work/<slug>/`, then write:

`spec.md`:
```
# <title>
## Problem
## Users and goals
## Scope
## Non-goals
## Acceptance criteria
- AC-1: <observable, testable behaviour, including unhappy paths>
## Constraints
## Decisions
- <decision>, because <rationale>
## Assumptions
- <what you assumed and the default you used>
## Open questions
```

`ledger.md`:
```
# <title>
status: spec-ready
lane: <your suggested lane, 1 or 2, with a one-line reason>
base: <git rev-parse HEAD>
branch: <current branch>

## Log
- Spec written by /crew:grill
```

If a decision will outlive this change, such as a technology choice or an architectural boundary, suggest recording it as an ADR.

## 5. Finish

Reply in at most 10 lines: the core decisions, any assumptions the user should double-check, and the spec path. Next step: `/crew:design <slug>` to design it (or `/crew:deliver resume <slug>` to design, build and review in one go), or edit `spec.md` first.
