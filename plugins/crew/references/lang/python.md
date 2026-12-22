# Python

**Checks crew-verify runs** (auto-detected): `ruff format --check` on changed files and `ruff check .` (when the project uses ruff), `mypy` or `pyright` (when configured), and `pytest -q`. Commands run through `uv run` or `poetry run` when the repo has their lockfile, or from `.venv/bin`. Full mode adds `pip-audit` when installed.

## Review traps
- Mutable default arguments (`def f(x=[])`), late-binding closures in loops, and module-level state shared across requests or tests.
- Broad `except Exception:` or bare `except:` that swallows errors. Catch specific exceptions, and re-raise with `raise ... from e` to keep the cause.
- Resource handling: files, sockets, DB sessions and locks need `with`. Watch for `requests` calls without `timeout=`.
- Async: blocking calls (`requests`, `time.sleep`, sync DB drivers, CPU-heavy work) inside `async def` stall the event loop. Fire-and-forget `create_task` without keeping a reference can be garbage-collected. Handle `CancelledError` correctly; do not swallow it.
- Type hints: `Any` leaking through public functions, `Optional` values used without narrowing, and `# type: ignore` without a reason.
- Security: `subprocess` with `shell=True` and interpolated input, `pickle`, `yaml.load` without `SafeLoader`, `eval` or `exec`, SQL built with f-strings, `tempfile.mktemp`, `random` used for tokens (use `secrets`), and `assert` used for validation (it is stripped under `-O`).
- Datetime: naive vs timezone-aware mixing. Use `datetime.now(timezone.utc)`, not `utcnow()`.
- Floats for money: use `Decimal` or integer minor units.
- Imports with side effects, circular imports, and heavy work at import time.

## Testing
- `pytest` with fixtures over setUp classes, and `pytest.mark.parametrize` for tables of cases.
- Property tests with `hypothesis`, freeze time with `time-machine` or `freezegun`, and use real services through `testcontainers`.
- Mock at boundaries with `unittest.mock.patch` on the name where it is looked up, not where it is defined. Prefer fakes for your own interfaces.
- Mutation testing with `mutmut`.
