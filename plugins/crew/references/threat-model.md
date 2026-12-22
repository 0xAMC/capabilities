# Lightweight threat model

Size it to the change. A new endpoint needs half a page, not a workshop.

## 1. What is being built
- **Entry points**: endpoints, message consumers, CLI commands, file or upload handlers, webhooks, scheduled jobs.
- **Assets**: data and capabilities worth stealing or abusing (personal data, money movement, credentials, admin actions, compute).
- **Trust boundaries** crossed: internet to service, service to service, user to tenant, application to database, CI to production.
- **Actors**: anonymous user, authenticated user, another tenant, an internal service, an operator, a compromised dependency.

## 2. Threats (STRIDE, per entry point)
| Category | Ask |
|---|---|
| Spoofing | Can a caller pretend to be another user or service? Is authentication enforced on every path, including internal ones? |
| Tampering | Can input, messages, tokens, or stored data be modified to change behaviour? Are prices, ids and roles taken from the client? |
| Repudiation | Are security-relevant actions audit-logged with actor, target and time? |
| Information disclosure | Can a caller read another user's or tenant's objects (IDOR)? Do errors, logs, or timing leak data? |
| Denial of service | Unbounded input sizes, expensive queries, regex backtracking, missing rate limits, amplification? |
| Elevation of privilege | Can a normal user reach admin actions, run code (injection, deserialisation, templates), or reach internal networks (SSRF)? |

## 3. Classes to check explicitly
Injection (SQL, NoSQL, OS command, LDAP, template), path traversal, SSRF (including redirects and DNS rebinding), XSS (stored, reflected, DOM), CSRF on cookie-auth endpoints, unsafe deserialisation, XXE, open redirects, mass assignment, broken object-level authorisation, JWT pitfalls (alg none, missing audience or expiry checks), weak randomness for tokens, secrets in code or logs, insecure defaults (debug on, permissive CORS, public buckets), over-broad IAM or container privileges, and new dependencies (maintenance, typosquats, install scripts).

## 4. Required controls (the most important output)
Turn each real threat into a concrete, testable requirement, for example:
- "GET /refunds/{id} returns 404 unless the refund belongs to the caller's account" (test: a cross-tenant request).
- "The webhook verifies the HMAC signature with a constant-time comparison before parsing the body".
- "The upload size is capped at 10 MB and the content type is checked by magic bytes".

Each control should become an acceptance criterion with a test.

## 5. Confirmed vs possible
In review mode, a **confirmed** finding names the attacker-controlled input, the path through the code (file:line), and the impact. Anything else goes under "Needs verification", along with what would confirm or refute it.
