# Migration safety

## Expand and contract (the default for any schema change)
1. **Expand**: add the new columns, tables or indexes in a backward-compatible way. New columns are nullable or have a cheap default. Old code keeps working.
2. **Migrate code**: write to both old and new, or to new with fallback reads. Deploy everywhere.
3. **Backfill**: in batches, resumably, idempotently, throttled, with progress logged. Verify counts and checksums afterwards.
4. **Switch reads** to the new shape. Deploy everywhere.
5. **Contract**: drop the old columns or tables in a later release, once no running code references them and rollback past that point is no longer needed.

Renames are an add, a copy and a drop, never an in-place `RENAME` while old code is still running.

## Locking and downtime (PostgreSQL-style; check your engine's equivalent)
- Create indexes concurrently (`CREATE INDEX CONCURRENTLY`), outside a transaction.
- Adding a NOT NULL column with a volatile default, changing a column type, and adding a foreign key without `NOT VALID` followed by `VALIDATE` can all take long or blocking locks.
- Set a `lock_timeout` and `statement_timeout` for migration sessions so a blocked migration fails fast instead of queueing all traffic behind it.
- Estimate on production-sized data. If a table has millions of rows, say how long the operation takes and what it locks.

## Compatibility during deploy
- Old and new application versions run against the same schema at the same time. Both must work at every step.
- ORMs: watch for code that selects `*` or maps all columns. A dropped column breaks old instances.
- Events, cache entries and serialised data written by the new code must stay readable by old code until it has rolled out completely, and the reverse.

## Rollback
- Every migration states its rollback, or states clearly that it is irreversible (data dropped, transformed lossy).
- Irreversible steps require a backup or snapshot plan, and explicit user approval before running against a real environment.

## Testing
- Run the migration up, and down if supported, against a copy with realistic data shapes and volume.
- Test the application at each intermediate step: old code on the new schema, new code on the old schema where the rollout allows it.
- Add a data-integrity check after any backfill.

## Red flags
`DROP`, `TRUNCATE`, `ALTER ... TYPE`, `NOT NULL` without a backfill, unbatched `UPDATE` or `DELETE`, a migration bundled into the same deploy as the code that needs it with no flag, and data fixes run by hand without a script under review.
