# 0128: The roles table has no persona

- **Date:** 2026-12-11
- **Who decided:** Orc-Dan (#31016 answer, #31018), from shared's seats-table: SPEC v5.5 §24 is the newer decision
  and stands. That section carries Bob's 12-10 order through creator #30499: "ship the agents scrubbed and they get
  generic personas no kong no nagatha etc." The designer wrote the amendment.
- **What changed in the spec:** SPEC-roles-table (2026-11-26):
  - §1, §2 and §4 drop `persona` from every `[roles]` row and from the defaults;
  - the table picks no voice, and the `voice-sarc` paragraph goes;
  - §5's resolver gives names only;
  - a status line, and §1's naming bullet, say that SPEC v5.5 §24.3's `[seats]` table governs a seat's name where
    the two documents differ.
- **Why:**
  - SPEC v5.5 §24.2 ships no voice skill and lets no shipped file name a persona. A `persona` field that picks a
    `voice-<persona>` skill contradicts that.
  - No production code read the field: `resolve_roles` only passed it on. So shared's seats-table removed it
    (commit 8d86dfa26, its `Chose:` line).
  - §24.3 reads every seat name through one function, from `[seats]`. SPEC-roles-table §1 said the `[roles]` table
    was the only thing that decides session names. Both cannot hold, and the newer one does.
