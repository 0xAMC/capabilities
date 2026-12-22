---
name: bootstrap
description: Set up the current repository for the crew plugin. Detects the stack and checks, proposes .crew/config.json with verify commands and risk paths, and reports missing tools and companion plugins.
disable-model-invocation: true
argument-hint: "[--write]"
---

# /crew:bootstrap

Set up this repo so `crew-verify`, the verify gate and `/crew:deliver` work well. Arguments: $ARGUMENTS

1. **Detect.** Run `crew-detect` and `crew-verify --list` and `crew-verify full --list`. Read the repo's own sources of truth: its CI workflow files (`.github/workflows/*`, `.gitlab-ci.yml` and so on), justfile, Makefile and package scripts, and the README's development section.
2. **Compare with CI.** The goal is that a local `crew-verify` passing means CI will pass. List the gaps between what CI runs and what crew-verify would run: missing steps, different flags, required services or env vars.
3. **Propose `.crew/config.json`.** Include only what auto-detection gets wrong or misses. Schema:

```json
{
  "verify": {
    "fast": ["cargo clippy --all-targets -- -D warnings", "cargo test"],
    "full": [{"name": "integration", "cmd": "just test-integration", "timeout": 1800}],
    "security": ["gitleaks detect --no-banner --redact"]
  },
  "riskPaths": ["migrations/", "src/auth/", "infra/", "*.proto"],
  "stopGate": "block",
  "guard": {"dangerousBash": "ask"},
  "format": true
}
```

   - `fast` must finish in a few minutes. It runs at the end of most turns that change code. Put slow suites in `full`.
   - `riskPaths`: directories and globs where any change means lane 2. Suggest them from what you see (auth, payments, migrations, public API definitions, infrastructure), and ask the user to confirm.
   - If the repo already has a `verify` recipe in justfile, Makefile or package.json, prefer pointing at it over duplicating commands.
4. **Tooling report.** List which of these are installed and which are missing, with one-line install hints:
   - security scanners: gitleaks, semgrep, osv-scanner, cargo-audit, pip-audit
   - language servers through the official plugins: `pyright-lsp`, `typescript-lsp`, `rust-analyzer-lsp`, `jdtls-lsp`
   - optional companion plugins: `claude-security` (deep security scans), `context7` (current library docs), `playwright` (browser end-to-end tests)
   
   Do not install anything yourself.
5. **Write.** Show the proposed config and the `.crew/.gitignore` (containing `work/`). Write them only after the user agrees, or immediately if `--write` was given. Then run `crew-verify` once and report its `RESULT:` line. Suggest committing `.crew/config.json` and `.crew/.gitignore` so the whole team gets the same checks.

`crew-verify` is on PATH while the plugin is enabled. If the command is not found, run `${CLAUDE_PLUGIN_ROOT}/bin/crew-verify` instead.
