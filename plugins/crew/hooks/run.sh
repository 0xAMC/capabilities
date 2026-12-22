#!/usr/bin/env bash
# Launch a crew hook with Python 3 (standard library only).
# Without Python the hooks step aside: they never block, and SessionStart says so once.
here="$(cd "$(dirname "$0")" && pwd)"
name="$1"
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1; then
    exec "$py" -I "$here/$name.py"
  fi
done
if [ "$name" = "session_start" ]; then
  printf '%s\n' '{"systemMessage":"crew plugin: Python 3 was not found on PATH, so the verify gate and write guard are off."}'
fi
exit 0
