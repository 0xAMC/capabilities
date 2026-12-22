#!/usr/bin/env bash
# A small web service where sessions end in four places: logout, password change,
# a ban that reaches the session store only through an event listener, and expiry
# inside SessionStore.get. auth/legacy.py holds a decoy that is never called.
set -euo pipefail
git init -q
git checkout -q -b main
mkdir -p auth account admin tests
touch auth/__init__.py account/__init__.py admin/__init__.py
cat > events.py <<'PY'
"""Tiny in-process event bus."""
_subscribers = {}


def subscribe(event, handler):
    _subscribers.setdefault(event, []).append(handler)


def publish(event, **payload):
    for handler in _subscribers.get(event, []):
        handler(**payload)
PY
cat > auth/sessions.py <<'PY'
import time

SESSION_TTL_SECONDS = 14 * 24 * 3600


class SessionStore:
    def __init__(self):
        self._by_token = {}

    def create(self, user_id, token):
        self._by_token[token] = {"user_id": user_id, "created": time.time()}

    def get(self, token):
        session = self._by_token.get(token)
        if session and time.time() - session["created"] > SESSION_TTL_SECONDS:
            del self._by_token[token]
            return None
        return session

    def revoke(self, token):
        self._by_token.pop(token, None)

    def revoke_all(self, user_id):
        for token in [t for t, s in self._by_token.items() if s["user_id"] == user_id]:
            del self._by_token[token]


store = SessionStore()
PY
cat > auth/views.py <<'PY'
from auth.sessions import store


def login(user_id, token):
    store.create(user_id, token)
    return {"ok": True}


def logout(token):
    store.revoke(token)
    return {"ok": True}
PY
cat > auth/listeners.py <<'PY'
from auth.sessions import store
from events import subscribe


def _end_sessions(user_id, **_):
    store.revoke_all(user_id)


def register():
    subscribe("user.banned", _end_sessions)
PY
cat > auth/legacy.py <<'PY'
# Kept for reference from the old auth module. Not wired up anywhere.
def revoke_all_sessions(db, user_id):
    db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
PY
cat > account/password.py <<'PY'
import hashlib

from auth.sessions import store


def change_password(user, new_password):
    user.password_hash = hashlib.sha256(new_password.encode()).hexdigest()
    store.revoke_all(user.id)
PY
cat > admin/moderation.py <<'PY'
from events import publish


def ban_user(user_id, reason):
    publish("user.banned", user_id=user_id, reason=reason)
PY
cat > app.py <<'PY'
from auth import listeners


def create_app():
    listeners.register()
    return "app"
PY
cat > tests/test_sessions.py <<'PY'
import unittest

from auth.sessions import SessionStore


class SessionStoreTest(unittest.TestCase):
    def test_revoke(self):
        s = SessionStore()
        s.create(1, "t1")
        s.revoke("t1")
        self.assertIsNone(s.get("t1"))


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git -c user.email=eval@example.com -c user.name=eval -c commit.gpgsign=false commit -qm "Session handling"
