---
max_turns: 80
timeout_seconds: 1500
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, Agent]
---

/crew:deliver Add note archiving: `archive_note(store, note_id)` in a new module `notes/archive.py` marks a note archived and records when. Archiving an unknown note, or one that is already archived, is an error. `list_notes` in `notes/store.py` leaves archived notes out unless it is called with `include_archived=True`. Put the tests in `tests/test_archive.py`. This is a lane 1 change.
