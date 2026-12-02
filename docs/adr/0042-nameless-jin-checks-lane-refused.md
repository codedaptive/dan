# 0042: A jin_checks lane entry with no name is refused

- **Date:** 2026-12-01
- **Who decided:** Orc-Codeteam-jj #23279, from Kong's send-back #23199 on zonetool's `ymkpouro` and zonetool #23278.
  Written into the spec by Designer-CodeteamJJ.
- **What changed in the spec:** SPEC-tatertot-stage5 §1, under "The form is a lane's", gains two points:
  - a manifest lane entry that lists `jin_checks` but has no `name` is refused. A call for its zone, or for the
    repository's root, exits 2 with one stderr line naming the entry, and makes no ccjin call;
  - a session whose lane has no entry at all keeps the path for a session with no lane.
- **Why:** the spec already said such an entry has a `name` (ADR 0033), but not what happens when it lacks one.
  Zonetool's reader treated a nameless entry as no lane. With no arguments, `zone-tool test-status` then ran a bare
  `ccjin status`, which selects every check of every zone for that session (Kong #23199, severity 2, at
  `zone/zone_tool/cmd_test_status.py:32`).
- **Not chosen:** treating a nameless entry as no lane, which is what selected every zone's checks.
