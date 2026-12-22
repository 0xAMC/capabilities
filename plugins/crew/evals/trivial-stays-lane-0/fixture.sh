#!/usr/bin/env bash
# A tiny repo with one typo. The pipeline must not start agents for this.
set -euo pipefail
git init -q
printf '# Demo\n\nCall `fetch()` to recieve the latest data.\n' > README.md
printf 'def fetch():\n    return []\n' > app.py
git add -A
git -c user.email=eval@example.com -c user.name=eval -c commit.gpgsign=false commit -qm init
