# TDD and debugging discipline

## Red, green, refactor
1. **Red**: write one test for the next behaviour. Run it. It must fail, and fail for the expected reason: an assertion, not a compile or import error you did not intend.
2. **Green**: write the simplest code that makes it pass. Do not add behaviour no test asks for.
3. **Refactor**: improve names and structure with all tests green. Run them again.
4. Repeat until the task's behaviours are covered, then run `crew-verify --fix`.

You may skip test-first for pure refactors (existing tests must stay green and unchanged), mechanical renames, configuration with no logic, and generated code. Say so in your report.

Never write the implementation first and the tests afterwards to match it. Tests written that way confirm the code you wrote, not the behaviour that was asked for.

## When a test fails unexpectedly
1. **Read the actual error**, all of it: message, stack, line. Do not pattern-match from the first line.
2. **Reproduce** it reliably, with the smallest command that shows the failure.
3. **Locate**: trace from the symptom back to where the wrong value first appears. Add temporary logging or assertions if needed, and remove them afterwards.
4. **Hypothesise once**: "X happens because Y". Make the smallest change that tests that hypothesis.
5. **Fix the cause, not the symptom.** No catch-all error handling, sleeps, retries, or widened assertions to make a failure disappear.
6. **Prove it**: the failing test passes, and nothing else broke.

## Stop rules
- Three failed fix attempts on the same problem: stop. Write down what you tried and what you observed, and report `BLOCKED` with that evidence. A fresh perspective is cheaper than a fourth guess.
- If a test is wrong, not the code, say so explicitly with the reason before changing the test.
- If a failure predates your change (check with `git stash`, `crew-verify`, `git stash pop`), report it and do not fix unrelated code.

## Before saying "done"
- The `RESULT:` line from `crew-verify` is PASS for the current tree.
- You read your own full diff, including untracked files.
- Every behaviour in the task has a test that would fail without your change.
