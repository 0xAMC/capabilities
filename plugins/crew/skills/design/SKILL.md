---
name: design
description: Design a change before code is written. Reads the spec (or the request) and the code, writes design.md and plan.md with a test plan, gets an independent design review for risky work, and asks for approval.
disable-model-invocation: true
argument-hint: "<slug from /crew:grill> | <request>"
---

# /crew:design

Design this: $ARGUMENTS

You write documents in this step, never production code. A good design matters more than fast code: take the time to get it right.

## 0. Work folder

If the argument names a work folder under `.crew/work/`, read its `spec.md` and `ledger.md`. Otherwise create `.crew/work/<slug>/` (slug: short kebab-case) and write `ledger.md`:

```
# <title>
status: design
lane: 2
base: <git rev-parse HEAD>
branch: <current branch>

## Log
```

With no spec, write a short `spec.md` first: problem, scope, non-goals, constraints, and acceptance criteria `AC-1…AC-n` that are observable and testable, unhappy paths included. Ask the user only what changes the design, up to four questions at once with AskUserQuestion, each with a recommended answer. For a deep interview, suggest `/crew:grill`.

Append a line to the ledger's log for each decision you make on the user's behalf: `- Ruling: <decision>: <why>`.

## 1. Understand before deciding

Read the code the change touches: entry points, the modules it extends, their tests, and how the codebase already solves similar problems. Follow existing patterns unless the spec requires otherwise, and say why when you diverge. Identify how it fails before deciding how it works: bad input, concurrency, partial failure, retries, upgrade or rollback with old and new code side by side. Load what applies from `${CLAUDE_PLUGIN_ROOT}/references/`: `distributed-systems.md`, `migration-safety.md`, `api-compatibility.md`, `lang/<lang>.md`.

State your assumptions and log each as a ruling. If the request reads more than one way, put the readings to the user rather than picking one silently. If a simpler approach meets the criteria, propose it, even when it is not what was asked. Design for the spec as written: no extension points, options or generality for needs that do not exist yet.

When there is a real choice, compare at most three options in a few lines each and pick one. Record a decision that will outlive this change as an ADR in the repo's ADR folder (`docs/adr/` if none exists). ADRs are public: no criterion or task ids, no work-folder paths.

## 2. Write design.md and plan.md

`design.md`: context, the approach and why, component and data changes, failure modes and how each is handled, compatibility and rollout, open risks. One or two screens; size it to the risk.

`plan.md`:

```
# Plan: <title>
Base: <sha>

## Test plan
| Criterion | Test (name it for the behaviour) | Level | File |

## T1: <imperative title>
- AC: AC-1, AC-2
- Files: path/one.rs (new), path/two.rs
- Tests: the test-plan rows this task makes pass
- Notes: patterns to copy, anything non-obvious

## Risks
## Questions
```

- **Test plan:** every acceptance criterion gets one or more tests at the level where it is observable (API, CLI, integration, public interface), unhappy paths included, with `${CLAUDE_PLUGIN_ROOT}/references/test-strategy.md` for the edge cases that matter. `/crew:build` writes these tests first.
- **Tasks:** usually 3–6, in dependency order, each a vertical slice that keeps the build green.
- **Questions** block approval: ask only what changes the design.

## 3. Independent design review (risky work)

When the change is risky (new module or service, public API or contract change, data model or migration, auth, money, concurrency, infrastructure, input from untrusted sources, or a `riskPaths` entry), start the `reviewer` agent: "Mode: design. Work folder: .crew/work/<slug>." Read its verdict with `grep -E "^(VERDICT|### \[)" .crew/work/<slug>/reviews/design.md`. Add its required controls to `spec.md` as acceptance criteria and to the test plan, and address its findings in the design. Its backlog lines go to `.crew/work/<slug>/backlog.md`.

## 4. Approval

Show the user the plan in at most 25 lines, so they can approve without opening the files: the approach; for each task or release, what changes, the gate that must hold before it starts, and how far it can be rolled back; for data changes, how it avoids long locks and large single writes; the design review's verdict and required controls; then the main risks and open questions. Set `status: awaiting-approval` and wait. On approval set `status: approved`. Next step: `/crew:build <slug>`.
