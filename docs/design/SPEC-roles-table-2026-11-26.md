# Roles and names: the manifest's [roles] table (withdrawn)

Status: withdrawn 2026-12-11 (ADR 0132). It was the approved design from creator #18487 (2026-11-26), which replaced
creator #18432 (the `orc_name` order). Its text is in git history.

**What governs instead.** SPEC v5.5 §24.3 names every seat: the manifest's `[seats]` table, read through one function,
`seat_name` (`share/codeteam_seat_name.py`), with a zone's coordinator named `<coordinator>-<zone>`. Nothing reads a
`[roles]` table. No manifest has one, and its resolver, its row defaults and its duplicate-name check are not built.

**Why it was withdrawn.** §24.3 (12-10, ADR 0123) reads every seat name through one function, so a second table that
also names sessions cannot stand beside it. The persona field went first (ADR 0128). Shared then removed the
`[roles]` resolver and row defaults, which had no caller (shared #31222).
