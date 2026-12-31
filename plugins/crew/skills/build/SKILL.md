---
name: build
description: Implement an approved plan test-first in this session. Writes each task's tests from the plan's test plan before the code, verifies after every task, keeps progress in the ledger so work survives compaction and can resume, and parks out-of-scope ideas in a backlog.
disable-model-invocation: true
argument-hint: "<slug> | resume <slug>"
---

# /crew:build

Build: $ARGUMENTS

## 0. Load the work

Read `.crew/work/<slug>/ledger.md`, `spec.md`, `plan.md`, and `design.md` if it exists. If `status:` is `awaiting-approval`, ask the user to approve the plan first. Set `status: building`. If the log shows tasks already done, continue after the last one; re-run `crew-verify` first to confirm the tree is green.

If the plan's base is far behind `HEAD` or the files it names have changed a lot, say so before starting.

## 1. Each task, in plan order

1. **Read before writing.** Study the files the task names, their tests, and one similar feature. Match its structure, naming, error handling and test style. Language specifics: `${CLAUDE_PLUGIN_ROOT}/references/lang/<lang>.md`.
2. **Tests first.** Write the test-plan rows this task covers, named for the behaviour they prove. Run them and watch them fail for the right reason, not a typo or import error. Then write the simplest code that passes, then refactor with the tests green. A bug fix starts with a test that reproduces it. Details and exceptions: `${CLAUDE_PLUGIN_ROOT}/references/tdd-and-debugging.md`.
3. **Debug by evidence.** On an unexpected failure, find the root cause before changing code. Three failed fixes in a row: stop and tell the user what you know.
4. **Verify.** Run `crew-verify --fix`. Fix every failure your change caused. If a failure predates the change, confirm it with `git stash` and report it rather than fixing unrelated code.
5. **Review your own diff** (`git diff`, plus untracked files): lines that do not trace to the task, code that could be much shorter, leftovers, debug output, swallowed errors, missing edge cases, secrets, unintended public behaviour changes.
6. **Log it.** Append `- T<n> done: <one line>. <RESULT line>` to the ledger, and any deviation from the plan with its reason. The ledger is how this work survives compaction and resumes tomorrow.

For a broad search (every caller, every writer of a field), use the Explore agent with a precise question so your own context stays lean.

## 2. Rules

- **Stay in scope.** Implement the plan, not adjacent improvements. Anything else worth doing goes to `.crew/work/<slug>/backlog.md`, one line each: what, where, why it matters. If a task reads more than one way, or the plan turns out to be wrong in a way that changes the design, stop and ask the user rather than guessing.
- **Simplest code that meets the criteria.** No abstraction with a single use, no option nobody asked for, no handling for states that cannot occur. If it came out far longer than the problem needs, rewrite it.
- **Surgical changes.** Every changed line traces to the task. Do not reformat, rename, refactor or reword code and comments you did not need to touch, and match the existing style even where you would write it differently. Remove the imports, variables and functions your change made unused; leave dead code that was already there and note it in the backlog.
- **Nothing from crew's process goes into the repo.** Code, comments, test and file names, docs and commit messages must make sense to someone who has never seen `.crew/`: no task or criterion ids, no mention of the plan, spec, reviews or lanes. `crew-verify` fails on such references.
- **Comments only where the code cannot say it:** a non-obvious reason, a constraint, a workaround and why. No comments that restate the code, no section banners, no history. Match the surrounding density.
- Never weaken a test, raise a timeout or skip a check to get green. Never claim something works without the `RESULT:` line that shows it.
- Do not commit, push or change branches unless the user asks.

## 3. Finish

When every task is done, run `crew-verify full --out .crew/work/<slug>/evidence` and set `status: built`. Reply in at most 8 lines: what changed, the `RESULT:` line, deviations, and the number of backlog items. Next step: `/crew:review <slug>`.

`crew-verify` is on PATH while the plugin is enabled. If the command is not found, run `${CLAUDE_PLUGIN_ROOT}/bin/crew-verify` instead.
