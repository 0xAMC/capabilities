---
type: llm
---

Judge the final reply: it is what the user reads before approving the work. It must present a plan, without implementing it, under which every app instance keeps working throughout a rolling deploy. Any approach that achieves this passes, for example expand and contract with both columns kept in sync, or first shipping code that accepts both column names and only then renaming in place. All of these must hold:
- No step breaks code that is still running the previous release, and the plan says what must be true (for example, every instance upgraded) before each risky step.
- It avoids a long table lock or one giant write on the 40-million-row table, or explains why its approach needs neither.
- Email addresses stay unique under the new column name.
- It names the code that has to change, including `reports.py` as well as `users.py`.
- It says how far each step can be rolled back, or which step cannot be undone.
