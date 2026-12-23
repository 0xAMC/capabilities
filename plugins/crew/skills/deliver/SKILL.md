---
name: deliver
description: Take a change from request to ready-to-ship in one command. Picks a lane by risk, then runs the crew steps in order (design, build, review with one fix round, PR notes), reading each step's instructions only when it gets there.
disable-model-invocation: true
argument-hint: "<what to build or fix> | resume <slug> | plan <request>"
---

# /crew:deliver

Deliver: $ARGUMENTS

This skill only sequences the other crew steps. Each step's instructions live in its own skill file: read that file when you reach the step, not before, and follow it with the work folder as its argument.

## 1. Start, resume, or plan only

- `resume <slug>`: read `.crew/work/<slug>/ledger.md` and continue from its `status:` (`spec-ready` or `design` → design; `approved` or `building` → build; `built` or `reviewing` → review; `changes-requested` or `fixing` → the review step's fix round, sections 4 and 5, without reviewing again).
- `fix <slug>`, or a request to fix review findings: the review step's fix round on that work item (or the most recent one with `status: changes-requested`), then the PR notes.
- `plan <request>`: run the design step only, then stop after approval.
- Otherwise triage.

## 2. Triage into a lane

Read `.crew/config.json` if it exists (`riskPaths`). Pick the lowest safe lane and tell the user in one line, with the reason. The user can override. When unsure, choose the higher lane.

| Lane | When | Steps |
|---|---|---|
| 0 | Small, clear, low-risk: a typo, a config tweak, a small contained fix | Do it now, run `crew-verify --fix`, done. No work folder. |
| 1 | A normal feature or fix that follows existing patterns | Short spec and plan, build, code review, PR notes |
| 2 | New module or service, public API or contract change, data model or migration, auth, money, concurrency, infrastructure, or a `riskPaths` entry | Full design with independent design review and your approval, build, code review, PR notes |

If a lane-2 request bundles parts that could ship separately, or its spec passes about 15 acceptance criteria, propose splitting it into separate deliveries first.

## 3. The steps

1. **Design:** `${CLAUDE_PLUGIN_ROOT}/skills/design/SKILL.md`. Lane 1: write a short spec and a plan of one to three tasks with a test plan, skip the design review, and do not wait for approval unless the user asked to see the plan. Lane 2: the whole step, ending with approval.
2. **Build:** `${CLAUDE_PLUGIN_ROOT}/skills/build/SKILL.md`.
3. **Review:** `${CLAUDE_PLUGIN_ROOT}/skills/review/SKILL.md` with `fix`, so one fix round runs automatically, followed by the PR notes.

## 4. Finish

Reply in at most 12 lines: lane, what changed, the verify `RESULT:` line, the review verdict, conditions carried forward, the number of backlog items with the path to `backlog.md` and any `[ASK]` items, and the next step: "Type `/ship` to commit, push and open the PR." Do not commit or push unless the user asks.

Stop and ask before anything destructive, irreversible or outside this repo: data migrations against real environments, deploys, force pushes.
