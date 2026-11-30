# 0024: A test call checks for missing paths before it widens a folder

- **Date:** 2026-11-30
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj's request (#21729), from Kong's check on shared's
  widen-exact-missing (shared #21726).
- **What changed in the spec:** SPEC-time-limits-2026-11-28 §4.1 said only that folder-widen runs when the request
  folder is missing paths, never on every test call. It now says how a test call decides:
  - it compares the folder's widen record with now, and runs nothing when they match;
  - when they differ, it runs `folder-widen --check`, which widens nothing, and widens only when the check does not
    exit 0;
  - the check writes no record, so while the record differs and nothing is missing, each test call runs the check and
    never the widen.
- **Why:** Kong's check found that the spec did not name the check. The check runs on every test call in that case,
  and the spec's "never runs on every test call" is about the widen. The check writes no record on purpose: the record
  does not cover files on the folder's disk outside jj's sparse set, so a record written on the check's answer could
  skip a widen that a new such file later makes needed (shared's `_paths_missing`).
- **What it replaces:** nothing. §4.1's rule stands.
