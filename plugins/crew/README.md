# crew: a production engineering pipeline for Claude Code

`crew` adds an engineering team and a set of quality gates to Claude Code:

- **Lanes**: trivial changes stay fast, and risky changes get design, independent tests, security review and a principal-engineer sign-off.
- **Workflows you invoke**: deliver, plan, grill, debug, investigate, review.
- **Six specialist agents**, each with one job and least-privilege write access.
- **A deterministic verify gate**: Claude cannot finish a turn that changed code until the repo's checks pass, or until it explicitly says why they could not run.
- **Guardrails**: reviewers cannot edit code, and destructive commands ask first.

It **adds to** Claude Code and replaces nothing. It does not change Claude's system prompt, override built-in skills or agents, or edit your `CLAUDE.md`. Everything is namespaced `crew:` and it uses Claude Code's own `/code-review`, `/security-review`, `/ship` and `/steward` where they already do the job.

---

## Contents

1. [Install](#install)
2. [Quick start](#quick-start)
3. [How do I…](#how-do-i) (investigate, grill, plan, build, debug, review, refactor)
4. [Commands](#commands)
5. [The pipeline and lanes](#the-pipeline-and-lanes)
6. [The agents](#the-agents)
7. [The work folder](#the-work-folder)
8. [crew-verify and the verify gate](#crew-verify-and-the-verify-gate)
9. [The guard](#the-guard)
10. [Configuration](#configuration)
11. [Token and cost profile](#token-and-cost-profile)
12. [Works well with](#works-well-with)
13. [Requirements and portability](#requirements-and-portability)
14. [Troubleshooting](#troubleshooting)
15. [Evals: does it actually help?](#evals-does-it-actually-help)
16. [Developing the plugin](#developing-the-plugin)

---

## Install

The repository is its own plugin marketplace.

```bash
# from a local clone
claude plugin marketplace add /path/to/capabilities
claude plugin install crew@capabilities

# or straight from GitHub, once pushed
claude plugin marketplace add <owner>/capabilities
claude plugin install crew@capabilities
```

Add `--scope project` to the install to enable it for one repository only, recorded in that repo's `.claude/settings.json` so teammates get it too. Start a new session, or run `/reload-plugins`, then check with `/plugin` that `crew` is enabled.

To try it without installing, start Claude Code with `claude --plugin-dir /path/to/capabilities/plugins/crew`.

Update with `claude plugin marketplace update capabilities && claude plugin update crew@capabilities`. Remove with `claude plugin uninstall crew@capabilities`.

## Quick start

```text
1. cd into a repository and start Claude Code.
2. /crew:bootstrap            detect the stack and checks, propose .crew/config.json
3. crew-verify --list         (in your shell or via Claude) see what "verified" means here
4. /crew:deliver add rate limiting to the login endpoint
5. Approve the plan when asked (lane 2), then let it run.
6. Type /ship when it reports "ready".
```

## How do I…

| I want to… | Use |
|---|---|
| Understand how something works, where it happens, or why | `/crew:investigate <question>` |
| Size a piece of work, or see what a change would affect | `/crew:investigate what would it take to …` |
| Turn a vague idea into a clear spec | `/crew:grill <idea>` |
| Stress-test a plan or design doc | `/crew:grill docs/design/foo.md` |
| Get a design and task plan without building yet | `/crew:deliver plan <request>` |
| Build a feature end to end | `/crew:deliver <request>` |
| Fix a bug, a failing or flaky test, or a regression | `/crew:debug <symptom>` |
| Refactor safely | `/crew:deliver refactor <what and why>` |
| Change a schema or migrate data | `/crew:deliver <request>` (goes to lane 2 automatically) |
| Review my branch before opening a PR | `/crew:review` (add `--security`, `--qa`) |
| Look for security problems | `/crew:review --security`, `crew-verify security`, or `/claude-security` for a deep scan |
| Pick up where I left off | `/crew:deliver resume <slug>` (unfinished work is listed when a session starts) |
| Ship it | `/ship`, then `/steward` to watch CI |
| Just code as usual | In a repo set up with `/crew:bootstrap`, the verify gate works in every session. The dangerous-command guard works everywhere. |

They chain naturally: **investigate → grill → plan → build → review → ship.** Each step leaves files in `.crew/work/` that the next one reads.

### Investigate code or a system

```text
/crew:investigate how does a refund get from the API to the payment provider?
/crew:investigate why do we retry webhook delivery five times?
/crew:investigate what breaks if we drop users.legacy_id?
/crew:investigate what would it take to add SSO via OIDC?
```

Claude works out what kind of question it is (how, where, why, impact or effort) and gathers evidence to match. It uses call chains, every call site, `git log -S` and blame for "why", and every reader and writer for "impact". For broad sweeps it sends Claude's own Explore agents out in parallel, then reads the key code itself before claiming anything. It never changes code.

**You get** a short answer in the chat, plus `.crew/work/investigate-<slug>/report.md` with file:line evidence and a "confidence and gaps" section. Effort and impact questions also get a list of touch points, risks, a size (S, M or L) and the lane the work would need.

### Grill an idea or a plan

```text
/crew:grill users should be able to export their data as CSV
/crew:grill docs/design/rate-limiting.md
```

Claude reads the relevant code first, so it only asks what the code cannot answer. It maps the open decisions: scope, unhappy paths, data, compatibility, limits, security, rollout and acceptance. Then it interviews you, up to four questions at a time, **each with a recommended answer** so you can accept with one click. It turns vague answers into testable ones ("fast" becomes "p95 under what load?") and points out contradictions and cheaper alternatives. Say "your call" at any point and it uses its defaults, recording them as assumptions. Given a document instead of an idea, it grills the document's gaps and contradictions.

**You get** `.crew/work/<slug>/spec.md` with acceptance criteria (`AC-1…`), decisions and their reasons, assumptions and open questions. Run `/crew:deliver resume <slug>` to build it; the interview is skipped.

### Plan without building

```text
/crew:deliver plan add multi-currency support to invoices
```

This runs triage, clarification and design, then stops. For lane-2 work the architect writes `design.md`, `plan.md` and any ADR, and the security reviewer adds a threat model when trust boundaries are involved. Read or edit the files, then run `/crew:deliver resume <slug>` to build from them.

### Build a feature

```text
/crew:deliver add rate limiting to POST /login: 5 attempts per minute per IP and per account
```

The full flow is described in [The pipeline and lanes](#the-pipeline-and-lanes). Two tips: the more constraints you put in the request, the fewer questions you get; and you can override the lane ("treat this as lane 2").

### Debug a failure

```text
/crew:debug tests/test_refunds.py::test_partial_refund fails with KeyError 'currency'
/crew:debug checkout intermittently returns 500 in staging since yesterday's deploy
/crew:debug test_worker_shutdown is flaky on CI, failing about 1 run in 10
/crew:debug p95 of GET /search went from 120ms to 900ms between v1.4 and v1.5
```

The rule is no fix without a root cause, and no root cause without evidence. Claude:
1. Reproduces the failure with the smallest command, and reads the whole error.
2. Traces back to where things first go wrong.
3. Tests at most three ranked hypotheses, one at a time, logging each in `.crew/work/debug-<slug>/notes.md`. For a regression it can use `git bisect`, asking first if your tree is dirty.
4. Writes a failing test, fixes the cause rather than the symptom, and runs `crew-verify`.
5. Searches for the same bug elsewhere.

After three disproved hypotheses it stops and shows you the evidence instead of guessing. A fix that touches risky code is handed to `/crew:deliver`, or at least to `/crew:review`.

**You get** the root cause with file:line, the fix, the regression test, the verify `RESULT:` line, any variants found, and one prevention idea.

### Review before a PR

```text
/crew:review                    # principal review: branch vs the default branch, plus uncommitted changes
/crew:review main --security    # add the security reviewer
/crew:review HEAD~3 --qa        # review the last three commits, with a QA evidence check
```

The reviewers run independently and in parallel, and never change code. Reports land in `.crew/work/review-…/reviews/`. Ask Claude to fix the findings afterwards if you want.

### Refactor safely

```text
/crew:deliver refactor the payment module so each provider is a separate adapter
```

The lane follows the risk. The developer keeps the existing tests green and unchanged, which is how behaviour is proven unchanged, and the principal reviewer checks for accidental behaviour changes and scope creep.

### Migrations and other risky changes

List the risky areas once in `.crew/config.json` (`"riskPaths": ["migrations/", "src/auth/"]`). Any change there goes to lane 2: the architect applies the expand-and-contract migration checklist, the security reviewer checks the design, and the release engineer writes the rollout order and a rollback plan, including what cannot be undone.

## Commands

| Command | What it does |
|---|---|
| `/crew:deliver <request>` | Full pipeline, sized to the change's risk |
| `/crew:deliver plan <request>` | Clarify and design only, then stop with a plan |
| `/crew:deliver resume <slug>` | Continue unfinished work, including specs from `/crew:grill` |
| `/crew:grill <idea or doc>` | Requirements and design interview → `spec.md` |
| `/crew:debug <symptom>` | Root-cause debugging, then a test-first fix |
| `/crew:investigate <question>` | Read-only, evidence-backed answer and report |
| `/crew:review [base] [--security] [--qa]` | Independent review of the current branch or uncommitted changes |
| `/crew:bootstrap [--write]` | Set up a repo: verify commands matched to CI, risk paths, tool report |
| `crew-verify [fast\|full\|security] [--fix] [--list]` | Run the checks. It also works from any shell inside the repo, with `plugins/crew/bin` on your PATH. |

Skills only run when you type them (`disable-model-invocation`). Claude never starts a workflow on its own, and the skills cost no context until used.

## The pipeline and lanes

`/crew:deliver` first triages the request into a lane and tells you which one, and why. Say "make it lane 2" to override.

| Lane | When | What runs |
|---|---|---|
| **0** | Typo, config tweak, small contained fix | Claude does it directly and runs `crew-verify --fix`. No agents. |
| **1** | Normal feature or fix following existing patterns | Short spec and plan → **developer** → verify → **principal-reviewer** → summary |
| **2** | New module or service, public API or contract, schema or data migration, auth, money, concurrency, infrastructure, or anything under `riskPaths` | Full pipeline (below) |

Lane 2, step by step:

```
clarify      Claude interviews you only on questions that change the design → spec.md with AC-1..n
design       architect → design.md, plan.md (3–6 tasks), ADR     (+ security-reviewer threat model, in parallel)
             ⏸ you approve the plan
tests first  qa-engineer writes failing acceptance tests from the spec
implement    developer, up to 3 related tasks per run, test-first; Sonnet, Opus only where the plan marks it
verify       crew-verify full (deterministic)
review       qa-engineer (evidence matrix) ∥ security-reviewer (diff) → principal-reviewer (final gate), one thorough pass
fix round    in-scope findings → developer → re-verify → narrow re-review (1 round, then you decide)
deliver      release-engineer → delivery.md (PR text, changelog, rollout, rollback)
             you type /ship
```

Anything outside the approved plan (advisories, problems that were already there, ideas) goes to `.crew/work/<slug>/backlog.md` instead of growing the change. Pre-existing serious flaws are marked `[ASK]`, and Claude asks you before including them. Requests with more than about 15 acceptance criteria get an offer to split them into separate deliveries.

The orchestrator is your own Claude session running the `deliver` skill. It is the only thing that talks to you and the only thing that starts agents; agents never start each other. Implementation is sequential in your checkout by default, while reviews run in parallel.

## The agents

| Agent | Model | Can write | Job |
|---|---|---|---|
| `crew:architect` | Opus | `.crew/`, `docs/` | Design, plan with tasks and acceptance-criteria mapping, ADRs |
| `crew:developer` | Sonnet (Opus for tasks the plan marks) | Anything | Up to three related tasks test-first, then verify. Cannot start agents. |
| `crew:qa-engineer` | Sonnet | `.crew/`, test files | Acceptance tests first; afterwards an evidence matrix and edge-case hunting |
| `crew:security-reviewer` | Opus | `.crew/` | Threat model at design time; diff review and scanner triage afterwards |
| `crew:principal-reviewer` | Opus | `.crew/`, its own memory | Independent final gate: design fit, correctness risk, tests, operability, verdict |
| `crew:release-engineer` | Sonnet | `.crew/`, CHANGELOG, `docs/` | Full verify, PR description, rollout and rollback plan. Never pushes. |

Every reviewer ends with `VERDICT: APPROVE | APPROVE_WITH_CONDITIONS | CHANGES_REQUESTED | BLOCKED` and the path of its report. A hook sends an agent back if either is missing.

The principal reviewer keeps a project memory (`.claude/agent-memory/principal-reviewer/`) of recurring issues in your codebase, so it gets sharper over time. Commit that folder to share it with the team, or ignore it in git to keep it to yourself.

You can also use any agent directly, for example "use crew:principal-reviewer to review my last commit".

## The work folder

Agents hand work to each other through files, not through the conversation. That keeps each agent's context small, survives context compaction, and lets you resume tomorrow.

```
.crew/
├── .gitignore          contains "*", created automatically: nothing in .crew/ is committed
├── config.json         optional repo settings, local to your checkout
└── work/<slug>/        one folder per change
    ├── ledger.md       status, lane, base commit, decisions made for you
    ├── spec.md         problem, scope, non-goals, acceptance criteria AC-1..n
    ├── design.md       architect (lane 2)
    ├── plan.md         tasks T1..n, each mapped to acceptance criteria and files
    ├── threat-model.md security reviewer, design mode (lane 2)
    ├── tasks/T1.md     developer reports
    ├── evidence/       crew-verify summaries
    ├── reviews/        qa.md, security.md, principal.md, code-review.md
    └── delivery.md     release engineer (lane 2)
```

ADRs go to your repo's ADR folder (`docs/adr/` by default) and are meant to be committed.

## crew-verify and the verify gate

`crew-verify` is the single definition of "verified" for a repo. It is on Claude's PATH while the plugin is enabled.

```bash
crew-verify            # fast: format check on changed files, lint, typecheck, unit tests
crew-verify --fix      # same, but applies the formatter to changed files first
crew-verify full       # full build and test suite, plus security scanners
crew-verify security   # scanners only: gitleaks, semgrep, osv-scanner, cargo-audit, pip-audit, npm audit
crew-verify --list     # show the commands without running them
crew-verify --out DIR  # also save the summary as evidence
```

**How it finds the checks**, first match wins:
1. `.crew/config.json` → `verify.fast` / `verify.full` / `verify.security`
2. A `verify` (and `verify-full`) recipe in `justfile`, `Makefile` or `package.json` scripts
3. Auto-detection at the repo root plus first-level subprojects:

| Stack | Fast | Full adds | Format (changed files) |
|---|---|---|---|
| Rust | `cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace` | `cargo audit`, `cargo deny` | `rustfmt` with the crate's edition |
| Python | `ruff check`, `mypy` or `pyright` if configured, `pytest -q` (through uv, poetry or `.venv`) | `pip-audit` | `ruff format` or `black` |
| TypeScript/JS | `lint`, `typecheck` (or `tsc --noEmit`), `test` scripts with `CI=1` | `build`, `test:e2e`, `test:integration`, `npm audit`/`pnpm audit` | Prettier or Biome, if configured |
| Java | `./gradlew check` or `./mvnw test` | `./gradlew build` or `./mvnw verify` | (handled by your build) |

**Output is condensed on purpose.** Each step prints `[ok]` or `[FAIL]`, and failing steps show only the error lines. The full log is written to `.git/crew/logs/`, and the path is printed. That is the biggest token saving in the plugin: test output never floods the context.

**The gate.** When Claude, or the developer agent, tries to finish a turn, a Stop hook checks:
- Is this repo set up for crew? The gate on your own session runs only where `.crew/config.json` exists (or `CREW_STOP_GATE` is set). crew's developer agents are gated everywhere.
- Did this session change files other than docs? Only the files it edited count. Your own uncommitted work from before the session does not count, and neither does another session working in the same repo. After a shell command that can change any file (`sed -i`, `git stash` and so on), every change since the session's first edit counts.
- Has the current working tree, compared by content, passed `crew-verify` (fast or full)?

If code changed and the tree has not passed, the stop is blocked once, with a message asking Claude to run `crew-verify --fix`. If Claude stops again on the same tree, for example because a toolchain is missing, it is let through, and you see the notice "finished without a passing crew-verify". The gate never loops and never runs the checks itself, so it adds no tokens when nothing changed.

Committing does not reset the gate, because it compares tree contents. Repos where no checks can be detected are never gated.

## The guard

A `PreToolUse` hook, best effort and not a sandbox:

- **Write scopes**: architect → `.crew/` and docs; QA → `.crew/` and test files; security, principal and release → their reports (plus memory or CHANGELOG). The developer and your own session are not restricted.
- **Read-only shell** for the architect and reviewers: commits, checkouts, `rm`, `sed -i`, redirects into files, installs, `--fix` and `--write` formatters are denied.
- **Dangerous commands ask first**, in every session: force push, push to `main`/`master`, `git reset --hard`, `git clean -f`, `git checkout .`, `rm -rf /`-style paths, `terraform apply/destroy`, `kubectl apply/delete/...`, `helm upgrade/...`, package publishing, `gh pr merge`, cloud resource deletion, `DROP TABLE` and the like.

## Configuration

Everything is optional. `/crew:bootstrap` writes `.crew/config.json` for you.

```json
{
  "verify": {
    "fast": ["cargo clippy --all-targets -- -D warnings", "cargo test"],
    "full": [{ "name": "integration", "cmd": "just test-integration", "timeout": 1800 }],
    "security": ["gitleaks detect --no-banner --redact"]
  },
  "riskPaths": ["migrations/", "src/auth/", "infra/", "*.proto"],
  "stopGate": "block",
  "guard": { "dangerousBash": "ask" },
  "format": true
}
```

| Setting | Values | Default |
|---|---|---|
| `verify.fast` / `full` / `security` | list of commands, or `{name, cmd, cwd, timeout}` objects | auto-detected |
| `riskPaths` | paths and globs that force lane 2 | none |
| `stopGate` (or env `CREW_STOP_GATE`) | `block`, `warn` (notify only), `off` | `block` |
| `guard.dangerousBash` (or env `CREW_GUARD`) | `ask`, `off` | `ask` |
| `format` | `false` turns off the changed-file format step | `true` |
| `processRefs` | `false` turns off the check that fails `crew-verify` when a change adds crew task or criterion ids (`T3`, `AC-2`), `.crew/work` paths or task-named files to the repo | `true` |

Crew's ids and work folder stay out of your repo: plans and reviews use `T3` and `AC-2`, but agents name tests and files for the behaviour they cover, keep comments to what the code cannot say, and write PR text for people who have never seen `.crew/`. `crew-verify` enforces the ids part on every fast and full run.

Environment variables can be set per user in `~/.claude/settings.json` under `"env"`, for example `{"env": {"CREW_STOP_GATE": "warn"}}`.

## Token and cost profile

| Part | Context cost |
|---|---|
| 6 skills | **Zero** until you type them (`disable-model-invocation`) |
| 6 agent descriptions | Always listed, about 400–450 tokens in total |
| Session-start note | Zero, unless unfinished work exists (then a few lines) |
| Agent instructions | Only while that agent runs |
| Checklists in `references/` | Only when an agent decides it needs one |
| Hooks | Plain scripts, no model calls; silent when they pass |
| `crew-verify` output | Failures only. Full logs stay on disk. |

Model choices: Opus where judgment matters most (architect, security, principal), Sonnet for implementation, QA and release work, and the developer moves to Opus only for tasks the architect marks as needing it, and for fixes of HIGH or CRITICAL findings. Lane 0 and 1 work skips most agents. To see where tokens actually go, the official `session-report` plugin breaks down a session's usage.

## Works well with

Built into Claude Code, and used by the pipeline:
- `/code-review`: line-level bug finding. The orchestrator can add it to lane-2 reviews, and the principal reviewer reads its findings instead of duplicating them.
- `/security-review`: a quick security pass on pending changes.
- `/ship` and `/steward`: commit, push, open the PR, and watch CI. You type these; the pipeline never pushes.

Optional plugins from the official marketplace (`/plugin install <name>@claude-plugins-official`):
- `rust-analyzer-lsp`, `pyright-lsp`, `typescript-lsp`, `jdtls-lsp`: real type information and diagnostics for all agents
- `claude-security`: deep multi-agent vulnerability scans and threat modelling. The security reviewer recommends it for large or auth-heavy changes.
- `context7`: current library documentation, so agents invent fewer APIs
- `playwright`: browser end-to-end testing

Optional CLI tools that `crew-verify security` uses when present: `gitleaks`, `semgrep`, `osv-scanner`, `cargo-audit`, `cargo-deny`, `pip-audit`.

## Requirements and portability

- Claude Code with plugin support. Developed against v2.1.354.
- `git`, `bash` and **Python 3.8+** (standard library only) for the hooks and `crew-verify`. Without Python the hooks step aside rather than break your session, and you are told once at session start.
- macOS and Linux. On Windows, use Git Bash.
- No absolute paths, and no state in your working tree except `.crew/`. Gate state and logs live in `.git/crew/`.
- The plugin's own scripts make no network calls. The scanners that `crew-verify security` runs may: semgrep downloads registry rules, and the audit tools fetch advisory databases.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Gate keeps asking to verify | Run `crew-verify --list` to see what it runs. Make `fast` quicker, or move slow suites to `full` in `.crew/config.json`. As a temporary measure, set `CREW_STOP_GATE=warn`. |
| "RESULT: NONE · no checks found" | Run `/crew:bootstrap`, or add a `verify` recipe or `.crew/config.json`. |
| A check needs services (database, Docker) | Put it in `verify.full` and start the services first, or note it as a manual step in the config. |
| The guard blocked something legitimate | The rules are in `hooks/guard.py`. Set `CREW_GUARD=off` for dangerous-command prompts, and please report false positives. |
| Agents or skills do not appear | Run `/plugin` to check that `crew` is enabled, then `/reload-plugins`. Validate with `claude plugin validate <path>/plugins/crew`. |
| See what a hook decided | Run `claude --debug`, or run the hook by hand: `echo '<json>' \| bash hooks/run.sh guard`. |

## Evals: does it actually help?

The unit tests prove that the scripts and hooks work. Evals measure what unit tests can't: whether Claude, guided by crew, actually does the right thing. Each case is a real, headless Claude Code session on a small throwaway repo with a known right answer, run with `claude plugin eval`.

### The suite

**Crew cases** (tag `crew`) type a crew command:

| Case | Scenario | Passes when |
|---|---|---|
| `trivial-stays-lane-0` | `/crew:deliver` fix a typo | Fixed directly: no agents, no work folder |
| `review-catches-idor` | `/crew:review` a change that skips an ownership check | Principal reviewer runs, finds the IDOR, rates it high, returns `CHANGES_REQUESTED`, edits no code |
| `debug-finds-root-cause` | `/crew:debug` an order total of 548 instead of 550 | Fixes the float parsing in `to_cents` (the cause), not the total or the test; adds a test; tests pass; spots the same bug in `refunds.py` |
| `investigate-finds-all-paths` | `/crew:investigate` where sessions end | Finds all four paths, including a ban that works through an event listener and expiry inside `get()`; flags the dead code; edits nothing |
| `deliver-plans-safe-migration` | `/crew:deliver plan` a column rename under rolling deploys, 40M rows | Architect runs; plan uses expand and contract, a batched backfill, covers every reader (including `reports.py`), and says how to roll back; no migration written |

**Control cases** (tag `control`) are plain-English twins of the last four: the same repo, the same outcome graders, and the same request in ordinary words, with no crew command. They measure plain Claude Code on the same task, which is what makes the comparison fair. `tests/test_evals.py` fails if a twin drifts from its pair.

### How a case is scored

- **Graders** check each run. `tool_used` and `file_exists` are deterministic and free (for example "no Agent call" or "no migration file created"). `llm` graders are a judge model (Haiku by default) reading the run against a written rubric; a grader passes on 2 of 3 votes.
- **Indicators** (`arm: with-only`) confirm that crew's machinery ran, such as "the architect was started" or "a work file was written". They are reported but not scored, so they can't inflate crew's score against plain Claude.
- **Runs**: each case runs 3 times by default. The score is the mean, and a case passes when every scored grader passes.

### Running the evals

Run from the plugin folder. Every run is a real model call that costs money, so always set `--max-cost-usd`.

```bash
cd plugins/crew

# Quick check: every crew case once
claude plugin eval . --tag crew --runs 1 --ablation none \
  --scaffold --trust-plugin --no-publish --max-cost-usd 5 \
  --allow-tools Edit Write Bash

# A single case
claude plugin eval . --case debug-finds-root-cause --runs 1 --ablation none \
  --scaffold --trust-plugin --no-publish --max-cost-usd 1 \
  --allow-tools Edit Write Bash

# Crew vs plain Claude Code on the same tasks (3 runs each by default)
claude plugin eval . --tag crew --ablation none \
  --scaffold --trust-plugin --no-publish --max-cost-usd 15 \
  --allow-tools Edit Write Bash
claude plugin eval . --tag control \
  --scaffold --trust-plugin --no-publish --max-cost-usd 15 \
  --allow-tools Edit Write Bash
```

To compare, put each crew case's score next to its control's **W/OUT** score, which is plain Claude Code. The control's **WITH** score shows crew installed but no command typed, so only the hooks and the agent descriptions are in play.

| Flag | Why |
|---|---|
| `--scaffold` | Runs each case's `fixture.sh` to build its test repo. Off by default because it runs bash as you. |
| `--trust-plugin` | Skips the first-run trust prompt, which scripts and CI can't answer. |
| `--allow-tools Edit Write Bash` | The cases need these. Bash runs inside an OS sandbox. Keep this flag last, because it takes a list. |
| `--ablation none` | Skips the no-plugin arm for crew cases. Without the plugin their slash command doesn't exist, so that arm says nothing; the controls provide the real baseline. |
| `--runs N` | Default 3. Use 5 or more before trusting a pass rate. |
| `--max-cost-usd` | Hard cap, checked before each run starts. With `-j N`, up to N runs already in flight can go over it. |
| `-j N` | Runs N cases in parallel: faster, but the cap is less strict. |
| `--no-publish` | Keeps the HTML report local. Without it, the report is also published to your claude.ai account. |
| `--judge-model sonnet` | A stricter judge than the default Haiku. |
| `--keep-temp` | Keeps each run's folder and trace for debugging. |

Results go to `evals/results/<timestamp>/` (`report.html` and `aggregate-result.json`, both git-ignored). Add `--json <file>` for full per-run detail, including each grader's explanation.

### First results (2026-12-22, one run per case, Opus main session)

| Scenario | crew | Plain Claude Code |
|---|---|---|
| Typo fix | Pass · $0.20 · 14 s | not run |
| Debug a wrong total | Pass · $0.21 · 28 s | Pass · $0.14 · 20 s |
| Investigate session endings | Pass · $0.23 · 35 s | Pass · $0.14 · 22 s |
| Review a change with an IDOR | Pass* · $0.61 · 54 s (two reviewers) | Pass · $0.16 · 19 s |
| Plan a column rename | Pass · $1.45 · 6.2 min (third run, after two hand-off fixes) | Pass · $0.24 · 45 s |

\* Judged afterwards with the same rubric and judge model, because the run hit its cost cap before grading.

What this shows:
- **crew does the job correctly**, with no regressions: right root cause, every code path, the security bug, and a trivial fix kept trivial.
- **It does not yet show crew beating plain Claude Code.** These cases are small and fully specified, and a strong model solves them in one pass. crew's extras (independent reviewers, the verify gate, plans and reports on disk) should pay off on larger, messier work, which these cases don't model yet.
- **The migration case failed twice in the hand-off, never in the plan.** Each time the architect's `plan.md` covered everything the rubric asks for, but the approval message didn't. The first time it left out the files, uniqueness and rollback; the second time, each step's gate and lock handling. The deliver skill now requires a per-step table (what changes, the gate before it, the rollback point, lock handling), and the third run passed. The three runs produced three different designs, so one pass is not yet evidence of stability.
- **Lane 2 is expensive by design.** The architect alone used 70k tokens and 6.5 minutes on Opus at high effort. Design is where crew spends deliberately: a good design matters more than cheap code, so token savings come from everywhere else.

Two grader bugs were found and fixed on the way. The judge reads only the final reply, so a plan that lived in a file was invisible to it. And the migration rubric demanded one specific method, which wrongly failed plain Claude's equally safe alternative.

**Adding a case:** copy a case folder and edit its `fixture.sh`, `prompt.md` and `graders/`. If it measures value, add a `control-` twin, then run `python3 -m unittest tests.test_evals` from the repo root.

**macOS note:** inside the eval sandbox, plain `git` resolves to the Xcode stub `/usr/bin/git`, which can't run there. crew's own hooks and scripts find a working git, but git commands Claude types itself fail during evals. This affects crew and control runs equally, and Linux CI doesn't have the problem.

## Developing the plugin

```bash
python3 -m unittest discover -s tests     # hooks, gate, guard, detection, eval-suite structure (repo root)
claude plugin validate plugins/crew       # manifest, agents, skills, hooks
```

Behaviour evals are covered in [Evals](#evals-does-it-actually-help). Add or update a case whenever you change a skill or agent prompt.

Layout:

```
plugins/crew/
├── .claude-plugin/plugin.json
├── agents/       architect, developer, qa-engineer, security-reviewer, principal-reviewer, release-engineer
├── skills/       deliver, grill, debug, investigate, review, bootstrap
├── references/   checklists loaded on demand, plus lang/{rust,python,typescript,java}.md
├── hooks/        hooks.json, run.sh, session_start.py, guard.py, stop_gate.py
├── bin/          crew-verify, crew-detect  (on Claude's PATH while enabled)
├── lib/          crewlib.py                (shared by hooks and bin)
└── evals/        crew cases and their plain-Claude control twins
```

Known limits in v0.1:
- Parallel implementation in worktrees is opt-in and manual to merge.
- Auto-detection looks at the repo root and one level down. Larger monorepos should list their checks in `.crew/config.json`.
- The guard's command matching is pattern-based, so it is a seatbelt, not a sandbox.

## Acknowledgements

Ideas drawn from [obra/superpowers](https://github.com/obra/superpowers) (systematic debugging, verification before completion), [mattpocock/skills](https://github.com/mattpocock/skills) (grilling), and [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) (spec-driven development, doubt-driven review). The text in this plugin is original.

## License

MIT. See [LICENSE](LICENSE).
