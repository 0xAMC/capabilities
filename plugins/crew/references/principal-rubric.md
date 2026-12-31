# Principal review rubric

Work through each heading. Ask the question, look for evidence in the diff, and record only what you can support. Skip headings that do not apply.

## Design fit
- Does the change solve the problem in the spec, at the right layer, in the codebase's existing style?
- Is there a simpler design that meets the same criteria? Is anything over-built for needs that do not exist yet: an abstraction with one user, options nobody asked for, error handling for states that cannot occur, far more code than the problem needs?
- Are module boundaries respected? Watch for new dependencies pointing the wrong way, leaked internals, and god objects.
- Will the next engineer understand why it is built this way? Is a non-obvious decision recorded in a comment or ADR?

## Correctness
- Trace each acceptance criterion through the code. Check boundaries: empty, one, many, max, negative, null or None, unicode, time zones, daylight-saving shifts.
- Check error paths: is every error handled, propagated with context, or deliberately ignored with a reason? Look for swallowed exceptions, `unwrap` and `!` on fallible values, and ignored return codes.
- Is state still consistent if the operation fails halfway?

## Concurrency and resources
- Is shared mutable state protected? Look for check-then-act races, lock ordering, async cancellation, and blocking calls on async runtimes.
- Are resources released on every path (files, connections, locks, transactions, subscriptions)? Are timeouts set on every network call?

## Compatibility
- Public APIs, wire formats, events, CLI flags, config keys and database schemas: will existing clients and old instances keep working during a rolling deploy? (See `api-compatibility.md` and `migration-safety.md`.)
- Is any behaviour change intended, and called out in the spec or changelog?

## Performance
- Is there new work in a hot path, N+1 queries, unbounded loops, memory or result sets, or missing pagination?
- Is something done synchronously that should be batched, cached or deferred, or the reverse?

## Security basics
- Is untrusted input validated at the boundary? Is authorisation checked for the specific object, not just the logged-in user?
- Are secrets kept out of code, logs and errors? Leave deep review to the security reviewer, but do not ignore the obvious.

## Tests
- Do the tests prove the acceptance criteria and the risky paths, not just the happy path?
- Can each test fail? Assertions on mocks, snapshot-only tests and tautologies prove nothing.
- Is the test at the right level, so integration risks are not hidden behind mocks? Are the tests deterministic, with no sleeps, real clocks or order dependence?

## Operability
- When this breaks in production, will someone know (logs with context, metrics, alerts) and be able to act (clear errors, runbook notes)?
- Is the config documented, with safe defaults? Can the feature be turned off or rolled back? (See `production-readiness.md`.)

## Maintainability
- Are names honest? Is complexity proportionate? Is there duplicated logic that will drift?
- Are there dead code, leftover debug output, TODOs without owners, or commented-out code?

## Severity guide
- **CRITICAL**: data loss or corruption, a security breach, an outage, or an irreversible bad migration.
- **HIGH**: wrong behaviour in a realistic case, a broken compatibility contract, a missing test for a risky path, or a race.
- **MEDIUM**: an edge-case bug, weak error handling, notable maintainability or operability debt.
- **LOW**: a minor clarity or style issue that is not covered by linters.
