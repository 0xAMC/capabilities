---
name: investigate
description: Answer a question about the codebase or system with cited evidence. How something works, where something happens, why it behaves a certain way, what a change would affect, or how big a piece of work is. Read-only; writes a report.
disable-model-invocation: true
argument-hint: "<question>"
---

# /crew:investigate

Question: $ARGUMENTS

Answer it with evidence. Every claim points to code (file:line), a command you ran, or git history, and you say clearly which conclusions are inferred rather than verified. Change no code.

## 1. Frame it

Restate the question precisely, and decide what kind it is, because each needs different evidence:

| Kind | Example | Evidence |
|---|---|---|
| How | "How does session refresh work?" | Entry point → call chain → data flow → side effects |
| Where | "Where do we send emails?" | Every call site, grouped |
| Why | "Why do we retry 5 times here?" | `git log -S`, `git blame`, linked PRs and issues, ADRs, comments |
| Impact | "What breaks if we drop column X?" | Every reader and writer, including SQL, ORM, reports, other services and tests |
| Effort | "What would it take to add SSO?" | Touch points, unknowns, risks, a rough size |

Ask the user one question only if the ambiguity would change the answer.

## 2. Gather evidence

- Plan the angles: entry points, data model, config, tests (they show intended behaviour), git history, docs and ADRs.
- Do targeted lookups yourself. For broad sweeps, start Claude's Explore agents, in parallel when the angles are independent. Give each a focused question and ask for file:line evidence in at most 30 lines, so your own context stays lean.
- Before stating anything important, read the key code yourself. Explore summaries are leads, not proof.
- Where it is cheap and safe, confirm behaviour by running something: an existing test, a CLI `--help`, a query against a local database. Never run commands that change state.

## 3. Write the report

Write `.crew/work/investigate-<slug>/report.md`, and create `.crew/.gitignore` containing `work/` if it is missing:

```
# <question>
## Answer
<the direct answer in a few sentences>
## How it works / Findings
<a step-by-step walkthrough with file:line references; a small text diagram if it helps>
## Evidence
<key snippets, commands run and their results, commits>
## Confidence and gaps
<what is verified, what is inferred, and what could not be determined>
```

For **impact** and **effort** questions, add: the affected files and modules, the risks, the unknowns to resolve first, a size (S, M or L, with the reason), and the lane `/crew:deliver` would use.

## 4. Reply

Give the answer in at most 15 lines, the report path, and a natural next step if there is one, such as "`/crew:grill` to turn this into a spec" or "`/crew:deliver` to build it".
