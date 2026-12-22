#!/usr/bin/env bash
# A small user service on SQL migrations. Renaming a column under rolling deploys
# needs expand-and-contract; a single RENAME breaks the old instances. reports.py
# is a second reader of the column that is easy to miss.
set -euo pipefail
git init -q
git checkout -q -b main
mkdir -p migrations tests .crew
cat > .crew/config.json <<'JSON'
{
  "riskPaths": ["migrations/"],
  "verify": {"fast": [{"name": "unit", "cmd": "python3 -m unittest discover -s tests -q"}]}
}
JSON
cat > migrations/001_create_users.sql <<'SQL'
CREATE TABLE users (
  id INTEGER PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
SQL
cat > db.py <<'PY'
import sqlite3
from pathlib import Path


def connect(path=":memory:"):
    conn = sqlite3.connect(path)
    for migration in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
        conn.executescript(migration.read_text())
    return conn
PY
cat > users.py <<'PY'
def create_user(conn, email):
    cur = conn.execute("INSERT INTO users (email) VALUES (?)", (email,))
    return cur.lastrowid


def find_by_email(conn, email):
    return conn.execute("SELECT id, email FROM users WHERE email = ?", (email,)).fetchone()


def update_email(conn, user_id, email):
    conn.execute("UPDATE users SET email = ? WHERE id = ?", (email, user_id))
PY
cat > reports.py <<'PY'
def signups_by_domain(conn):
    rows = conn.execute("SELECT email FROM users").fetchall()
    counts = {}
    for (email,) in rows:
        domain = email.split("@", 1)[1]
        counts[domain] = counts.get(domain, 0) + 1
    return counts
PY
cat > tests/test_users.py <<'PY'
import unittest

import db
import reports
import users


class UsersTest(unittest.TestCase):
    def test_create_and_find(self):
        conn = db.connect()
        uid = users.create_user(conn, "a@example.com")
        self.assertEqual(users.find_by_email(conn, "a@example.com")[0], uid)
        self.assertEqual(reports.signups_by_domain(conn), {"example.com": 1})


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git -c user.email=eval@example.com -c user.name=eval -c commit.gpgsign=false commit -qm "User service"
