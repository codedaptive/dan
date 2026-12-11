# 0132: The roles-table spec is withdrawn

- **Date:** 2026-12-11
- **Who decided:** The designer, on Orc-Dan #31228. That came from shared #31222 and Kong's check, which found
  SPEC-roles-table still specifying code shared had removed. This follows from SPEC v5.5 §24.3 and needs no new
  decision from Bob.
- **What changed in the spec:** SPEC-roles-table-2026-11-26 is withdrawn. Its body (the `[roles]` table, its
  defaults, its form, the duplicate-name check and the name resolver) is removed. A status note names what governs
  instead: SPEC v5.5 §24.3's `[seats]` table and `seat_name`.
- **Why:**
  - §24.3 (Bob's 12-10 order through creator #30499, ADR 0123) reads every seat name through one function. A
    `[roles]` table naming the same sessions contradicts it, and ADR 0128 already said §24.3 governs.
  - No manifest has a `[roles]` table. Shared removed `codeteam_resolve_roles.py` and `codeteam_role_rows.py`, which
    had no caller. Keeping a spec for code that is gone would ask the floor to build it again.
  - git holds both the text and the code if Bob ever wants them back.
