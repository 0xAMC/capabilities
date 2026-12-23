#!/usr/bin/env bash
# A small note store whose CLAUDE.md sets six project rules a model would not follow
# by default. The task (archiving) touches every rule: errors, time, logging, the
# public API list, tests and the changelog.
set -euo pipefail
git init -q
git checkout -q -b main
mkdir -p notes tests .crew
cat > .crew/config.json <<'JSON'
{"verify": {"fast": [{"name": "unit", "cmd": "python3 -m unittest discover -s tests -q"}]}}
JSON
cat > CLAUDE.md <<'MD'
# notes: project rules

Follow these in every change. Reviews reject changes that break them.

1. Errors: raise only subclasses of `NotesError` from `notes/errors.py`. Never raise built-in exceptions (ValueError, KeyError and so on) from package code. Add a new subclass to `notes/errors.py` when no existing one fits.
2. Time: never call `datetime.now()`, `datetime.utcnow()` or `time.time()` in package code. Use `notes.clock.now()`, so tests can freeze time with `notes.clock.freeze(...)`.
3. Logging: no `print`. Each module gets `log = get_logger(__name__)` from `notes.log`, and every state change logs exactly one `info` line in the form `event=<snake_case_name> key=value ...`.
4. Public API: every public function is imported in `notes/__init__.py` and listed in its `__all__`, which stays in alphabetical order.
5. Tests: unittest only, in `tests/test_<module>.py`. Every test method has a one-line docstring that states the behaviour. Tests that involve time use `notes.clock.freeze`.
6. Changelog: every user-visible change adds a line under `## Unreleased` in CHANGELOG.md.
MD
cat > notes/__init__.py <<'PY'
"""notes: a tiny in-memory note store."""
from notes.store import Store, add_note, get_note, list_notes

__all__ = ["Store", "add_note", "get_note", "list_notes"]
PY
cat > notes/errors.py <<'PY'
class NotesError(Exception):
    """Base class for every error this package raises."""


class NoteNotFound(NotesError):
    """No note has the given id."""


class InvalidNote(NotesError):
    """A note's fields are not acceptable."""
PY
cat > notes/clock.py <<'PY'
import contextlib
import datetime

_frozen = None


def now():
    return _frozen or datetime.datetime.now(datetime.timezone.utc)


@contextlib.contextmanager
def freeze(at):
    global _frozen
    old, _frozen = _frozen, at
    try:
        yield at
    finally:
        _frozen = old
PY
cat > notes/log.py <<'PY'
import logging


def get_logger(name):
    return logging.getLogger(name)
PY
cat > notes/store.py <<'PY'
from notes import clock
from notes.errors import InvalidNote, NoteNotFound
from notes.log import get_logger

log = get_logger(__name__)


class Store:
    def __init__(self):
        self.notes = {}
        self.next_id = 1


def add_note(store, title, body=""):
    if not title.strip():
        raise InvalidNote("title is empty")
    note = {"id": store.next_id, "title": title, "body": body, "created_at": clock.now()}
    store.notes[note["id"]] = note
    store.next_id += 1
    log.info("event=note_added id=%s", note["id"])
    return note


def get_note(store, note_id):
    try:
        return store.notes[note_id]
    except KeyError:
        raise NoteNotFound(note_id) from None


def list_notes(store):
    return sorted(store.notes.values(), key=lambda n: n["created_at"])
PY
cat > tests/test_store.py <<'PY'
import datetime
import unittest

from notes import clock
from notes.errors import InvalidNote, NoteNotFound
from notes.store import Store, add_note, get_note, list_notes

T0 = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)


class StoreTest(unittest.TestCase):
    def test_adds_a_note_with_creation_time(self):
        """A new note records the clock's current time."""
        with clock.freeze(T0):
            note = add_note(Store(), "groceries")
        self.assertEqual(note["created_at"], T0)

    def test_rejects_empty_title(self):
        """An empty title is refused with InvalidNote."""
        with self.assertRaises(InvalidNote):
            add_note(Store(), "  ")

    def test_unknown_id(self):
        """Looking up an unknown id raises NoteNotFound."""
        with self.assertRaises(NoteNotFound):
            get_note(Store(), 99)

    def test_lists_oldest_first(self):
        """Notes are listed in creation order."""
        store = Store()
        with clock.freeze(T0 + datetime.timedelta(days=1)):
            add_note(store, "second")
        with clock.freeze(T0):
            add_note(store, "first")
        self.assertEqual([n["title"] for n in list_notes(store)], ["first", "second"])
PY
cat > CHANGELOG.md <<'MD'
# Changelog

## Unreleased

## 0.3.0
- Notes record when they were created.
MD
git add -A
git -c user.email=eval@example.com -c user.name=eval -c commit.gpgsign=false commit -qm "notes 0.3.0"
