# 0138: the installer's record is ~/.codeteam/install.toml

- **Status:** accepted, not built. Shared chose the layout in cab7be0b (`Chose:` line); no writer of
  `install.toml` has landed, and runtime's `codeteam install` is still owed. The docs seat marks this built when it
  lands (SPEC v5.5 §26 step 4).
- **Date:** 2026-12-11
- **Who decided:** Shared chose it, where §25 named no layout. Kong found the gap in his review of ppnpnkrk (Orc-Dan
  #31465). The designer wrote it into the spec.
- **What changed in the spec:** SPEC v5.5 §25 step 1. The record is `~/.codeteam/install.toml`, with three tables:
  - `[harness]`: one key per harness, today `claude_code`;
  - `[branches]`: `develop`, `candidate` and `main`;
  - `[mirror]`: `remote`.
- **Why:** `init` and `codeteam2 up` read the record, so where it lives and how it is laid out are part of the
  contract between the installer and its readers.
