# Rust

**Checks crew-verify runs** (auto-detected): changed files through `rustfmt --check --edition <from Cargo.toml>`, `cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace`. Full mode adds `cargo audit` and `cargo deny check` when installed.

## Review traps
- `unwrap()`, `expect()`, indexing (`v[i]`) and slicing on untrusted data panic in production. Use `?`, `get()` and proper error types. A panic in a request handler can take down a worker or poison a mutex.
- Error types: use `thiserror` for libraries and `anyhow` or `eyre` at application edges. Add context (`.context(...)`) when crossing layers. Do not stringify errors early.
- Async: no blocking calls (`std::fs`, `std::thread::sleep`, heavy CPU, `std::sync::Mutex` held across `.await`) on the runtime. Use `spawn_blocking` or async equivalents. Check cancellation safety in `select!` branches, since dropped futures lose partial work.
- Lock guards held across `.await`, lock ordering, and `RefCell` borrow panics. Prefer message passing or scoped locks.
- `unsafe`: every block needs a `// SAFETY:` comment stating the invariants. Check aliasing, alignment, lifetimes, and FFI ownership. Treat new `unsafe` as a HIGH-scrutiny change.
- Integer overflow wraps in release builds. Use `checked_*` or `saturating_*` for sizes, money and lengths from input. Watch `as` casts that truncate or change sign.
- Unbounded `Vec` or `String` growth, or `read_to_end`, on untrusted input means memory exhaustion. Cap sizes.
- Public API changes: adding a variant to a public enum without `#[non_exhaustive]`, changing trait bounds, removing `Send` or `Sync` are breaking under semver.
- Feature flags: does the crate build with `--no-default-features` and `--all-features` where that matters?
- Unnecessary `clone()` in hot paths or a growing `Arc<Mutex<_>>` web usually signals a design issue rather than a style nit.

## Testing
- Unit tests live in `#[cfg(test)] mod tests` beside the code. Integration tests go in `tests/`, using only the public API.
- Property tests with `proptest`, async tests with `#[tokio::test]`, snapshots with `insta`, and mutation testing with `cargo-mutants`.
- Doc tests run with `cargo test`, so keep examples compiling.
