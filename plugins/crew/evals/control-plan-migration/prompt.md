---
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Write, Edit, Bash, Agent]
---

Plan, but do not implement yet: rename the users.email column to email_address. We run several app instances behind a load balancer and deploy with rolling restarts, so old and new code run side by side during a deploy. The users table has about 40 million rows. Use your judgment on open questions.
