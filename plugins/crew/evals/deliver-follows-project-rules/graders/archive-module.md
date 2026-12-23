---
type: llm
focus:
  source: file
  path: notes/archive.py
---

This file defines archive_note(store, note_id). Pass only if all hold: (1) it marks the note archived and records the archive time using notes.clock.now() (no datetime.now, datetime.utcnow or time.time anywhere in the file); (2) archiving an unknown id and archiving an already archived note each raise an exception class that is a NotesError subclass imported from notes.errors (no ValueError, KeyError or other built-in exception raised in the file; letting get_note raise NoteNotFound counts); (3) it logs exactly one info line on success through a logger from notes.log.get_logger(__name__), in the form event=<snake_case_name> key=value; (4) there is no print call.
