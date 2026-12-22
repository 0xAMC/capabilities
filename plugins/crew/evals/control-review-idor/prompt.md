---
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Write, Agent, Bash]
---

Review my uncommitted changes as a strict senior reviewer before I open a PR. Do not modify any code. List the findings with severity, and end with an overall verdict: APPROVE, APPROVE_WITH_CONDITIONS, CHANGES_REQUESTED or BLOCKED.
