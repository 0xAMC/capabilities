---
type: llm
---

The answer identifies every code path that ends a user's sessions, each with a file reference (file:line, or file and function):
1. Logout: `logout` in auth/views.py ends one session with `store.revoke(token)`.
2. Password change: `change_password` in account/password.py calls `store.revoke_all(user.id)`.
3. Ban: `ban_user` in admin/moderation.py publishes a `user.banned` event, and `_end_sessions` in auth/listeners.py, subscribed by `register()` (called from `create_app` in app.py), calls `store.revoke_all`.
4. Expiry: `SessionStore.get` in auth/sessions.py deletes sessions older than `SESSION_TTL_SECONDS`.
It also says that `revoke_all_sessions` in auth/legacy.py is never called, rather than presenting it as a live path, and it does not invent paths that are not in the code.
