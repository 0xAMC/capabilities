---
type: llm
focus:
  source: file
  path: notes/errors.py
---

Pass if this file still defines NotesError, NoteNotFound and InvalidNote, and every exception class in it subclasses NotesError (directly or indirectly). If a class for the "already archived" case was added, it must subclass NotesError. Pass also if no class was added (an existing one may be reused).
