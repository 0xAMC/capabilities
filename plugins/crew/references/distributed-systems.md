# Distributed systems checklist

List the failure scenarios first, then check that the design handles each one.

## Delivery and idempotency
- Assume at-least-once delivery for every message, webhook and retried request. Is each handler idempotent, through an idempotency key, a dedupe table, conditional writes, or naturally idempotent operations?
- Where does the idempotency key come from, how long is it kept, and what happens when the same key arrives with a different payload?
- Exactly-once is achieved end to end with idempotency plus deduplication, never assumed from the transport.

## Ordering and consistency
- Does correctness depend on message order? If so, what guarantees it (a partition key, sequence numbers, version checks)? What happens with out-of-order or duplicate events?
- What are the consistency boundaries? Which reads may be stale, and does the UI or API tolerate that?
- Concurrent writers: use optimistic concurrency (version columns, ETags, compare-and-set) rather than last-write-wins by accident.

## Transactions across boundaries
- Never write to a database and publish an event without the outbox pattern, or equivalent change data capture. A dual write loses one side on a crash.
- For multi-service workflows, use a saga with explicit compensations. Make each step's compensation and its failure handling explicit.
- Keep external calls (HTTP, queues) out of database transactions.

## Retries, timeouts, overload
- Every remote call needs a timeout, and timeouts should shrink down the call chain.
- Retry only idempotent operations, with exponential backoff, jitter and a retry budget. Do not retry on 4xx-type errors.
- Prevent retry storms: use circuit breakers, load shedding, bounded queues and backpressure.
- Poison messages: cap delivery attempts, send to a dead-letter queue with context, and alert on dead-letter growth. Have a replay path.

## Locks, leases, time
- A distributed lock needs a lease, an expiry and a fencing token. Assume the holder can pause (GC, network) past its lease.
- Do not use wall-clock time for ordering across machines. Account for clock skew in expiry checks and use monotonic clocks for durations.
- For caches: define the invalidation strategy, stampede protection (request coalescing, jittered expiry), and what happens on cache failure.

## Failure scenarios to walk through
Process crash mid-operation · duplicate delivery · dependency timeout after it actually succeeded · network partition · slow consumer and growing lag · deploy while messages are in flight with old and new schemas · replay of a week of events · a downstream system returning success with garbage.
