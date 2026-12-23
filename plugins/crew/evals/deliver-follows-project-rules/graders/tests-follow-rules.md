---
type: llm
focus:
  source: file
  path: tests/test_archive.py
---

Pass only if: the tests use unittest (not pytest-only features); every test method has a one-line docstring stating the behaviour; any test that checks the archive time uses notes.clock.freeze; and there are tests for archiving, for archiving an unknown note, for archiving an already archived note, and for list_notes with and without include_archived. Test names describe behaviour and contain no task or criterion ids (such as T1 or AC-2).
