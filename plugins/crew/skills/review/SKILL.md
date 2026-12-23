---
name: review
description: Independent review by the crew reviewer agent, in a fresh context. Reviews a work item from /crew:build, the current branch, or a design; adds a security pass for risky changes; can run one fix round and write the PR notes.
disable-model-invocation: true
argument-hint: "[<slug> | <base ref>] [design] [security] [fix]"
---

# /crew:review

Arguments: $ARGUMENTS

## 1. What to review

- **A work item** (`<slug>`, or the most recent folder under `.crew/work/` with `status: built`): base and spec come from its ledger. If its `status:` is `changes-requested` and the argument says `fix`, the review is already done: go straight to step 4 with the existing `reviews/code.md`.
- **Otherwise the current branch:** base is the ref given, or `git merge-base HEAD origin/HEAD`, falling back to `main` or `master`. If there is nothing to review, say so and stop. Create `.crew/work/review-<short-sha>-<yyyymmdd>/` with `ledger.md` (`status: reviewing`, `base: <sha>`) and a short `spec.md` inferred from the commits and the user's words, marked as inferred.
- **`design`:** review the design and plan instead of code (the step `/crew:design` runs for risky work).

## 2. Evidence

For a code review, make sure the current tree has a passing check: run `crew-verify --out <folder>/evidence` and note the `RESULT:` line. Do not fix anything at this step.

## 3. Start the reviewer

Start the `reviewer` agent: "Mode: <code|design>. Work folder: <folder>. Base: <sha>." Add "security" when the argument says so or when the change touches auth, input handling, secrets, crypto, infrastructure or a `riskPaths` entry from `.crew/config.json`. For an inferred spec add "The spec is inferred: judge intent from the commits and code." Read the verdict with `grep -E "^(VERDICT|### \[)" <report>`; do not paste the report into the chat. Move its `## Backlog` lines to `<folder>/backlog.md`.

If the verdict is `CHANGES_REQUESTED` and no fix round follows now, set `status: changes-requested` in the ledger and tell the user how to continue: reply "fix the findings", or later `/crew:deliver resume <slug>` or `/crew:review <slug> fix`. None of these repeats the review.

## 4. Fix round (when the argument says `fix`, or the user agrees)

Set `status: fixing` in the ledger (this also turns the verify gate on).

1. Collect every CRITICAL, HIGH and MEDIUM finding, plus any LOW the reviewer marked required, into `<folder>/reviews/fixes.md`.
2. Fix them in this session, test-first, following the rules in `${CLAUDE_PLUGIN_ROOT}/skills/build/SKILL.md` section 2. Under each finding in `fixes.md`, note the files and lines that fixed it. Run `crew-verify --fix`.
3. Start the reviewer again: "Mode: re-review. Work folder: <folder>. Fixes: reviews/fixes.md."

One round is the default. If the re-review still requests changes, stop and ask the user: show the open findings and recommend another round, shipping with conditions, or moving them to the backlog. `BLOCKED` means stop and ask. `[ASK]` backlog items: ask the user whether to include each one.

## 5. PR notes (work items, once approved)

Write `<folder>/delivery.md`, for a reader who has never seen `.crew/`, with no task or criterion ids:
- **PR title and description:** what and why, notable design decisions, how it was tested (commands and what they cover).
- **Changelog entry** in the repo's style; add it under the unreleased section if the repo keeps a CHANGELOG.
- **Rollout and rollback** when the change is deployed or migrates data: order, flags, config, what to watch, exact rollback steps, and what cannot be undone. `${CLAUDE_PLUGIN_ROOT}/references/production-readiness.md` has the checklist.

Set `status: ready`. Reply in at most 12 lines: the verdict, CRITICAL and HIGH findings with file:line, what was fixed, backlog count and any `[ASK]` items, and the next step: "Type `/ship` to commit, push and open the PR." Do not commit or push unless the user asks.

`crew-verify` is on PATH while the plugin is enabled. If the command is not found, run `${CLAUDE_PLUGIN_ROOT}/bin/crew-verify` instead.
