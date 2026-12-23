---
name: deliver
description: Take a change from request to ready-to-ship through the crew pipeline. Triages it into a lane, clarifies requirements, designs, implements test-first, verifies, gets independent reviews, and prepares delivery.
disable-model-invocation: true
argument-hint: "<what to build or fix> | resume <slug> | plan <request>"
---

# /crew:deliver

You are the orchestrator for this request: $ARGUMENTS

You coordinate; specialists do the work. You are the only one who talks to the user, the only one who starts agents (agents never start each other), and the keeper of the work folder. Keep your own context lean: pass agents file paths, not file contents, and read their reports' verdict lines rather than whole files unless you need detail.

## 0. Start or resume

- `resume <slug>`: read `.crew/work/<slug>/ledger.md` and continue from its status. `status: spec-ready` means `/crew:grill` already wrote `spec.md`: confirm the lane (step 1), skip the interview, and go to design (step 3).
- `plan <request>`: run steps 1–3 only, then stop after presenting the plan.
- Otherwise create `.crew/work/<slug>/` (slug: short kebab-case name). If `.crew/.gitignore` does not exist, create it containing `work/` so the work folder stays out of git. Write `ledger.md`:

```
# <title>
status: triage
lane: ?
base: <output of git rev-parse HEAD>
branch: <current branch>

## Log
```

Update `status:` at every phase (triage → clarify → spec-ready → design → awaiting-approval → implementing → verifying → reviewing → fixing → delivering → ready | done | blocked). Append one line to the log for each decision you make on the user's behalf: `- Ruling: <decision>: <why>`.

## 1. Triage into a lane

Read `.crew/config.json` if it exists (`riskPaths`, `lanes`). Pick the lowest lane that is safe, and tell the user in one line, with the reason. The user can override.

| Lane | When | Pipeline |
|---|---|---|
| 0 | Small, clear, low-risk: a typo, config tweak, or small contained fix | Do it yourself in this session, then run `crew-verify --fix`. No agents, no work folder. |
| 1 | A normal feature or fix that follows existing patterns | Short spec and plan by you → developer → verify → principal review → summary |
| 2 | Any of: new module or service, public API or contract change, schema or data migration, authentication or authorisation, money, concurrency or distributed behaviour, infrastructure, a file under `riskPaths` | The full pipeline below, with plan approval |

When unsure between two lanes, choose the higher one.

## 2. Clarify (lanes 1–2)

Write `spec.md`: problem, scope, non-goals, constraints, and acceptance criteria as `AC-1…AC-n`. Each criterion must be observable and testable, and must include unhappy paths.

**Split large requests (lane 2).** If the request bundles parts that could ship separately, or the spec passes about 15 acceptance criteria, propose splitting it into separate deliveries (one slug each, in a recommended order) before designing. Keep it as one only if the user prefers.

Ask the user only questions whose answers change what gets built. Batch up to four in one AskUserQuestion call, each with a recommended default. Lane 1: ask only if the request is genuinely ambiguous. Lane 2: interview until scope, failure behaviour and compatibility expectations are unambiguous. For a deeper interview, suggest `/crew:grill`. If the user says "use your judgment", decide, record a Ruling, and move on.

## 3. Design (lane 2; lane 1 writes its own short plan)

- **Lane 1:** write `plan.md` yourself: one to three tasks in the format the architect uses (`## T1: …` with AC, Files, Depends on, Tests).
- **Lane 2:** start `architect` with: "Work folder: .crew/work/<slug>. Design the change in spec.md and write design.md and plan.md." If the change touches trust boundaries, input handling, auth, secrets or infrastructure, start `security-reviewer` in parallel with "Mode: design. Work folder: .crew/work/<slug>." When both finish, add the threat model's required controls to `spec.md` as acceptance criteria. If they change the design, ask the architect to update the plan.
- **Approval (lane 2):** show the user the plan in at most 25 lines, so they can approve without opening `plan.md`: the approach; then, for each step or release, what changes (files or modules), the gate that must hold before it starts (for example, every instance runs the previous release), how far it can be rolled back, and, for data changes, how it avoids long locks and large single writes; then the main risks and open questions. Set `status: awaiting-approval` and wait. Do not write code before approval.

## 4. Implement

1. **Acceptance tests first (lane 2):** start `qa-engineer` with "Mode: acceptance-first. Work folder: .crew/work/<slug>." It writes failing tests for the acceptance criteria.
2. **Tasks, in plan order, one developer at a time** in this checkout. Give one developer up to three consecutive tasks that share files or context, so it reads the code once. Prompt: "Work folder: .crew/work/<slug>. Implement tasks T<n>[, T<m>]. Base: <sha>." Add "The acceptance tests in <files> must pass when all tasks are done" for lane 2.
   - Model: the developer runs on Sonnet. Pass `model: "opus"` only for a group that contains a task the plan marks `Model: opus`.
   - `STATUS: NEEDS_CONTEXT` or `BLOCKED`: answer from the spec or the codebase if you can, otherwise ask the user. Then start a fresh developer with the answer.
   - Run tasks in parallel only if the user asks, and only for tasks with disjoint files and no dependencies. Use `isolation: "worktree"`. Worktrees branch from the default branch and do not contain `.crew/work/`, so put the full task text in the prompt and merge the branches afterwards.

## 5. Verify

Run `crew-verify --out .crew/work/<slug>/evidence` (lane 2: `crew-verify full --out …`). On failure, start a developer with the failing summary, never the raw log, then verify again.

## 6. Review (read-only; run reviewers in parallel where possible)

- **Lane 1:** `principal-reviewer` with "Work folder: .crew/work/<slug>."
- **Lane 2:** first, in parallel, `qa-engineer` ("Mode: verification. Work folder: …") and `security-reviewer` ("Mode: review. Work folder: …"). You may also run the built-in `/code-review` on the diff for line-level bugs and save its findings to `reviews/code-review.md`. Then start `principal-reviewer`, which reads those reports.

Read each verdict with `grep -E "^(VERDICT|### \[)" <report>`.

## 7. Fix round

If any reviewer returns `CHANGES_REQUESTED`:
1. Collect every in-scope CRITICAL, HIGH and MEDIUM finding, plus any LOW finding a reviewer marked as required, into `reviews/fixes-1.md` with report paths. Everything else goes to the backlog.
2. Start one developer to fix them, with "Report: tasks/fixes-1.md" (`model: "opus"` if any finding is HIGH or above). Then verify.
3. Re-run only the reviewers that requested changes: "Re-review: the findings in reviews/<x>.md, fixed as listed in tasks/fixes-1.md. Read the fix report and the lines it changed; do not reopen code the fix did not touch."

One round is the default. If a re-review still requests changes, stop and ask the user: show the open findings and recommend one of: another round, ship with conditions, or move them to the backlog. `BLOCKED` from any reviewer means: stop and ask the user.

## 8. Deliver

- **Lane 2:** start `release-engineer` with "Work folder: .crew/work/<slug>." It runs the full checks and writes `delivery.md`.
- **Lane 1:** add a short PR description to the ledger yourself, with no task ids or crew terms in it.

Set `status: ready` and finish with a summary of at most 12 lines: lane, what changed, the verify `RESULT:` line, each verdict, conditions carried forward, the number of backlog items with the path to `backlog.md` and any marked `[ASK]`, and the next step. The next step is usually: "Type `/ship` to commit, push and open the PR (and `/steward` to watch CI)". Do not commit, push or open PRs yourself unless the user asks.

## Ground rules

- **No silent scope growth.** Work outside the approved plan goes to `.crew/work/<slug>/backlog.md`, one line each: what, where, why it matters, and the source (a reviewer, a developer report, you). This covers reviewers' backlog sections, LOW findings, problems that predate the change, and your own ideas. Add something to the change only when an acceptance criterion needs it, or when the user agrees after you ask, which you must for any `[ASK]` item.
- Evidence or it did not happen. Report checks by their `RESULT:` lines; never say "tests pass" without one.
- Do not repeat work that agents already do. Do not re-review code yourself after the principal reviewer, and do not paste reports into the chat.
- Task and criterion ids, lanes and work-folder paths stay in `.crew/`. Code, comments, test and file names, commit messages and PR text never mention them. Keep comments to what the code cannot say.
- Stop and ask the user before anything destructive, irreversible, or outside this repo: data migrations against real environments, deploys, force pushes.

`crew-verify` is on PATH while the plugin is enabled. If the command is not found, run `${CLAUDE_PLUGIN_ROOT}/bin/crew-verify` instead.
