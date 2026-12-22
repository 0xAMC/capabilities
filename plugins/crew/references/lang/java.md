# Java

**Checks crew-verify runs** (auto-detected): Gradle `./gradlew check` (fast) and `./gradlew build` (full), or Maven `./mvnw -B -ntp test` (fast) and `verify` (full). Formatting and static analysis come from the build itself (Spotless, Checkstyle, Error Prone, SpotBugs) if configured, so there is no separate format step.

## Review traps
- Nulls: returning null from collections or optionals, `Optional.get()` without a check, `Optional` used as a field or parameter. Validate inputs at boundaries (`Objects.requireNonNull`, bean validation).
- Exceptions: catching `Exception` or `Throwable` broadly, swallowed exceptions, losing the cause when wrapping, checked exceptions leaking through layers, and `InterruptedException` swallowed without restoring the interrupt flag.
- Resources: streams, connections and readers not in try-with-resources. Thread pools that are never shut down.
- Concurrency: shared mutable state without synchronisation, `HashMap` shared across threads, check-then-act on concurrent maps (use `compute` or `putIfAbsent`), `SimpleDateFormat` shared across threads, double-checked locking without `volatile`. Prefer immutable objects and records.
- Spring and JPA: `@Transactional` on private or self-invoked methods does nothing (proxy bypass). Watch transaction boundaries around remote calls, lazy-loading outside a session, N+1 queries from entity graphs, `equals` and `hashCode` on entities, field injection (prefer constructor injection), and missing `readOnly = true` on queries.
- `equals` and `hashCode` contracts, mutable keys in hash collections, `BigDecimal` compared with `equals` (scale-sensitive; use `compareTo`), `double` for money.
- Security: string-concatenated JPQL or SQL, deserialisation of untrusted data (`ObjectInputStream`, permissive Jackson default typing), XXE in XML parsers (disable DTDs), logging secrets, permissive CORS or CSRF disabled without reason.
- Time: `LocalDateTime` for instants (use `Instant` or `OffsetDateTime`), `new Date()`, and the system clock used directly (inject a `Clock`).

## Testing
- JUnit 5 with AssertJ. Use Spring test slices (`@WebMvcTest`, `@DataJpaTest`) rather than `@SpringBootTest` everywhere.
- Real databases and brokers with Testcontainers, not H2 pretending to be Postgres.
- Property tests with jqwik, mutation testing with PIT, architecture rules with ArchUnit.
- Mockito only at boundaries. Verify behaviour, not every interaction.
