# API and contract compatibility

Applies to REST and GraphQL APIs, gRPC and protobuf, events and messages, CLI flags, config files, library public APIs, and database schemas that other systems read.

## Backward compatible (safe)
- Adding an optional field, endpoint, enum value (only if consumers tolerate unknown values), or optional parameter with a default.
- Relaxing validation, if no consumer relies on the rejection.

## Breaking (needs versioning, deprecation, or coordination)
- Removing or renaming a field, endpoint, flag or config key. Changing a type, unit, format, or the meaning of a value.
- Making an optional field required, adding a required parameter, or tightening validation.
- Changing defaults, error codes or status codes, pagination behaviour, ordering, or idempotency semantics.
- Protobuf: reusing or renumbering field tags, or changing a field's type. Reserve removed tags and names.
- Library APIs: changing a signature, a trait or interface, panic or exception behaviour, or minimum runtime versions.

## Design rules for new interfaces
- Errors are structured and stable: a machine-readable code, a human message, and no internal details.
- Mutating operations that clients may retry accept an idempotency key.
- Collections paginate (cursor-based for large or changing sets) and have a maximum page size.
- Time values are ISO-8601 UTC or epoch with a documented unit. Money uses an integer minor unit plus a currency.
- Version from day one where the interface is external: a URL or header version, or schema evolution rules for events.
- Validate at the boundary with an explicit schema, and reject unknown fields only where that is intended.

## Process for a breaking change
Add the new form → deprecate the old one (docs, headers, logs of who still uses it) → migrate consumers → remove the old form after a stated window. Record the decision in an ADR and the changelog.
