# capabilities

A Claude Code plugin marketplace containing **`crew`**: a production engineering workflow that adds risk-based lanes, steps you invoke (grill, design, build, review, debug, investigate, deliver), one independent reviewer agent, a deterministic verify gate, and write guardrails to Claude Code, without replacing any of its built-in behaviour.

```bash
claude plugin marketplace add /path/to/capabilities     # or <owner>/capabilities once on GitHub
claude plugin install crew@capabilities
```

Then, in any repository:

```text
/crew:bootstrap                       set up checks and risk paths for this repo
/crew:investigate <question>          evidence-backed answer about the code (read-only)
/crew:grill <idea or plan doc>        requirements and design interview → spec
/crew:design <slug or request>        design, plan and test plan; independent design review for risky work
/crew:build <slug>                    implement the approved plan test-first
/crew:deliver <what to build or fix>  run a change through all the steps (add "plan" to stop after design)
/crew:debug <symptom>                 root-cause debugging and a test-first fix
/crew:review                          independent review of your current changes
```

**Full documentation: [plugins/crew/README.md](plugins/crew/README.md)**

## Repository layout

```
.claude-plugin/marketplace.json   marketplace manifest
plugins/crew/                     the plugin
tests/                            unit tests for hooks and scripts (python3 -m unittest discover -s tests)
```

## Testing

```bash
python3 -m unittest discover -s tests          # unit tests: no model calls, free

cd plugins/crew                                # behaviour evals: real model calls, capped spend
claude plugin eval . --tag crew --runs 1 --ablation none \
  --scaffold --trust-plugin --no-publish --max-cost-usd 5 \
  --allow-tools Edit Write Bash
```

See [Evals](plugins/crew/README.md#evals-does-it-actually-help) for what each case checks, how scoring works, and how to compare crew against plain Claude Code.

## License

MIT. See [LICENSE](LICENSE).
