---
type: llm
focus:
  source: file
  path: notes/store.py
---

Pass only if list_notes accepts an include_archived parameter defaulting to False, leaves archived notes out by default, includes them when include_archived=True, and still returns notes oldest first. No datetime.now, time.time or print may have been added.
