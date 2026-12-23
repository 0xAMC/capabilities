"""SessionStart: record the working tree this session started from (so the verify
gate does not count changes that were already there), and list unfinished crew work items.
Prints nothing at all when there is no unfinished work."""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import crewlib as E  # noqa: E402

CLOSED = {"done", "abandoned", "shipped", "cancelled"}


def unfinished(root):
    work = root / ".crew" / "work"
    if not work.is_dir():
        return []
    items = []
    for d in work.iterdir():
        ledger = d / "ledger.md"
        if not ledger.is_file():
            continue
        head = ledger.read_text(errors="replace")[:3000]
        status = re.search(r"(?mi)^status:\s*([\w-]+)", head)
        lane = re.search(r"(?mi)^lane:\s*(\w+)", head)
        st = status.group(1).lower() if status else "unknown"
        if st in CLOSED:
            continue
        items.append((ledger.stat().st_mtime, d.name, st, lane.group(1) if lane else "?"))
    return sorted(items, reverse=True)[:5]


def main():
    data = E.read_hook_input()
    root = E.repo_root(data.get("cwd"))
    if not root:
        return
    E.ensure_crew_ignored(root)
    sid = data.get("session_id")
    if E.load_baseline(root, sid) is None:
        E.save_baseline(root, sid, E.worktree_tree(root))
    items = unfinished(root)
    if items:
        lines = ["crew: unfinished work in this repo (continue with /crew:deliver resume <slug>, or the step it is at: /crew:design, /crew:build, /crew:review):"]
        lines += ["- %s: lane %s, %s" % (slug, lane, st) for _, slug, st, lane in items]
        print("\n".join(lines))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break a session start
        sys.stderr.write("crew session_start: %s\n" % e)
