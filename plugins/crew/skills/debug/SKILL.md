---
name: debug
description: Systematic root-cause debugging of a bug, failing or flaky test, crash, error report or regression. Reproduce, gather evidence, test one hypothesis at a time, fix test-first, verify, and check for the same bug elsewhere.
disable-model-invocation: true
argument-hint: "<symptom, error message, failing test, or issue link>"
---

# /crew:debug

Find and fix the root cause of: $ARGUMENTS

The rule: **no fix without a root cause, and no root cause without evidence.** Guessing at fixes wastes more time than investigating.

Keep notes in `.crew/work/debug-<slug>/notes.md`. Record each hypothesis, how you tested it, and the result. The notes survive context compaction, and they become the report.

## 1. Reproduce

- Find the smallest command that shows the failure: one test, one request, one script. Run it and read the **whole** error: message, stack, file:line.
- If it does not reproduce, collect what you can before asking the user: logs, versions, environment, inputs, and recent changes (`git log --since=... -p -- <paths>`). Ask only for what you cannot get yourself.
- For a flaky failure, run it in a loop to measure how often it fails, and look for shared state, ordering, time, randomness and concurrency.

## 2. Locate

- Trace backwards from the symptom to where the wrong value or state **first** appears. Use the stack, then the data flow.
- For a broad search, such as every writer of a field or every caller of a function, use Claude's Explore agent with a precise question and ask for file:line evidence only. This keeps your own context small. Do narrow lookups yourself.
- **A regression with a known good commit:** `git bisect run <repro command>` finds the culprit mechanically. It moves your checkout, so ask the user first if the tree has uncommitted changes, and always run `git bisect reset` afterwards.

## 3. Hypothesise and test, one at a time

- Write down at most three ranked hypotheses, each with the evidence for and against it.
- Test the cheapest one that tells them apart first: a targeted log line, an assertion, a minimal failing test, or a bisect. Change one thing at a time.
- If two or three independent hypotheses each need wide code reading, you may check them in parallel with Explore agents, one hypothesis each.
- **Stop rule:** after three disproved hypotheses or failed fixes, stop. Present the evidence and what you ruled out, and ask the user. Do not keep guessing.

## 4. Fix, test first

1. Write a test that reproduces the bug and fails for the right reason.
2. Fix the **cause** with the smallest change that does it, without refactoring on the way. No catch-all error handling, retries, sleeps or loosened assertions to hide the symptom.
3. Make the test pass, then remove temporary logging. Name the test for the behaviour, and add a comment only if the fix is not obvious from the code.
4. Run `crew-verify --fix` and record the `RESULT:` line.

**When to escalate instead of fixing in-session:** the fix touches a `riskPaths` entry from `.crew/config.json`, auth, data migrations or concurrency, or grows beyond a small change. In that case write the root cause into the notes and hand over with `/crew:deliver fix <bug>: root cause in .crew/work/debug-<slug>/notes.md`, or at least run `/crew:review` on the fix.

## 5. Look for variants

The same mistake usually exists elsewhere. Search for the pattern that caused it: the same API misuse, the same missing check. List any other instances you find. Fix them only if they are trivially identical, and report the rest.

## 6. Report

Reply in at most 12 lines:
- **Root cause**: one to three sentences, with file:line.
- **Why it happened**: the missing check, wrong assumption, or race.
- **Fix** and the **test added**.
- **Verify**: the `RESULT:` line.
- **Variants** found.
- **Prevention**: one suggestion, such as a lint rule, a type, or a test pattern.

Detailed discipline is in `${CLAUDE_PLUGIN_ROOT}/references/tdd-and-debugging.md`.

`crew-verify` is on PATH while the plugin is enabled. If the command is not found, run `${CLAUDE_PLUGIN_ROOT}/bin/crew-verify` instead.
