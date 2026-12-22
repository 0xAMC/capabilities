# Test strategy

Aim for the most confidence per test, not the most coverage. Every test should protect a behaviour someone relies on.

## Choose the level
| Level | Use for | Avoid |
|---|---|---|
| Unit | Pure logic, branching, calculations, parsing, edge cases | Mocking everything around a few lines of glue |
| Integration | Database queries, serialisation, framework wiring, a real broker or cache (testcontainers or similar) | Asserting internal calls |
| Contract | Boundaries between services or teams: the provider's and consumer's expectations of an API or event schema | Duplicating end-to-end tests |
| End-to-end | A few critical user journeys | Covering every edge case this way: slow and flaky |
| Property-based | Invariants: round-trips (decode(encode(x)) == x), idempotency, ordering, "never negative", parser robustness | Cases where no clear invariant exists |

Tools: Rust `proptest`, Python `hypothesis`, TypeScript `fast-check`, Java `jqwik`.

## What every change needs
- A test per acceptance criterion, including the unhappy paths: invalid input, unauthorised, not found, conflict or duplicate, dependency failure, timeout.
- For a bug fix, a test that failed before the fix.
- For concurrency-sensitive code, a test that exercises the race, for example parallel requests with the same idempotency key.
- For compatibility promises, a test that old payloads, events and config still parse.

## Quality checks
- **Can it fail?** Break the code mentally, or actually, and check that a test goes red. Mutation testing on the changed files (cargo-mutants, mutmut, Stryker, PIT) is the strongest form of this.
- **Assert behaviour, not implementation.** Check outputs, state and emitted events, not which private method was called.
- **Mocks only at boundaries you do not own**, or that are slow or nondeterministic. Prefer fakes and real local dependencies over deep mock chains.
- **Deterministic.** Use injected clocks and random seeds. No sleeps; poll with a timeout. No shared global state or dependence on test order.
- **Readable.** The test name states the behaviour (`rejects_refund_exceeding_charge`). Arrange, act, assert. Use one reason to fail where practical.

## Edge-case prompts
Empty, one, many, maximum, max+1 · zero and negative · null or None or undefined · unicode, emoji, right-to-left text, very long strings · time zones, daylight-saving shifts, leap days, clock skew · duplicate submission · partial failure mid-operation · concurrent modification · pagination boundaries · large payloads · locale-specific number and date formats.
