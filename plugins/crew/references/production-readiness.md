# Production readiness

Use for anything that is deployed, migrated, or changes runtime behaviour. Report each applicable item as OK, RISK (with severity and remedy), or N/A.

## Deploy and rollback
- Can the change be deployed with zero downtime under rolling deploys? Can old and new versions run side by side?
- Rollback: is it a single revert or redeploy? List what is not reversible: data migrations, sent messages, emitted events, external calls.
- Is risky behaviour behind a feature flag or kill switch, with a safe default?
- Is the order of operations defined: migrations, config and secrets, then code, then flag flip?

## Data
- Are migrations backward compatible (expand and contract)? Is lock time acceptable on production-sized tables? See `migration-safety.md`.
- Do backfills run in batches, resumably, with idempotent steps?
- Are backups and restore implications understood for destructive steps?

## Dependencies and failure
- What happens when each dependency is slow, down, or returns garbage? Are there timeouts, retries with backoff and jitter, circuit breaking, and fallbacks?
- Could retries amplify an outage (a retry storm)? Is the work idempotent under retry?
- Are queues bounded? Is there backpressure? Where do poison messages go (a dead-letter queue)?

## Observability
- Are there structured logs with request or correlation ids at decision points and failures, and no secrets or personal data in them?
- Are there metrics for the new path: rate, errors, duration, saturation? Is there a business metric where relevant?
- Are there alerts on symptoms that matter, linked to a runbook or at least an explanation? Are tracing spans propagated across new boundaries?

## Configuration and secrets
- Are new config keys documented, validated at startup, and given safe defaults per environment?
- Are secrets taken from the secret store, not env files in the repo? Is rotation possible without a deploy?

## Capacity and performance
- What is the expected load, and the headroom? Are there new hot queries, and are they indexed?
- Are resource limits (memory, connections, threads) sized for the new work?

## Health and lifecycle
- Do health and readiness checks reflect the new dependencies, without making transient dependency failures fatal?
- Graceful shutdown: is in-flight work drained or safely abandoned?

## Security and compliance
- Is authorisation enforced on new endpoints? Is there rate limiting on expensive or abusable operations?
- Is personal data handled under its retention and deletion rules?

## Output
A short risk register: `| # | Area | Risk | Severity | Evidence | Remedy |`. Rows go only for RISK items.
