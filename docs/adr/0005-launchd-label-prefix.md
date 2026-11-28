# 0005: Launchd labels move from com.bob to com.codeteam

- **Date:** 2026-11-28
- **Who decided:**
  - Bob's operator rule, through creator: #5146 (2026-11-21), "this is open-source software, so no component,
    label, path or name carries a person's name. When the conversion touches the launchd jobs, rename the
    com.bob.codeteam-* labels the same way". Repeated in #20004 (2026-11-27): use `com.codeteam.*` for every team.
  - Orc-Codeteam-jj, on how it is built:
    - general.log 2026-11-27 19:15: one set, so nothing runs on mixed names;
    - general.log 2026-11-27 19:23 (#20094): shared's prefix constants first, in two steps;
    - general.log 2026-11-28 10:27: readers match both prefixes, creator reinstalls the jobs, and a later order drops
      the old prefix.
  - Coord-buildq: #20374.
  - Written by Designer-CodeteamJJ at Orc's request (#20647), after buildq found that no spec held it (#20646).
- **What changed in the spec:** a new file, `docs/design/SPEC-launchd-labels-2026-11-28.md`, with these sections:
  - the prefix: one place, `share/codeteam_runner_jobs.py`, imported and never written out;
  - reading: match both prefixes, and take the new label when both are installed;
  - installing: boot out the `com.bob.` job and remove its plist whether or not the bootout worked, then load the new
    job; creator reinstalls the jobs after the set publishes;
  - how the switch lands: one set, `launchd-label-neutral`;
  - dropping `OLD_LABEL_PREFIX` by a later order;
  - what was not chosen.
- **Why:**
  - The label switch was built and held in four members (buildq, runtime, land, shared) with no spec behind it, so
    Kong had no section to judge it against.
  - Bob's rule says what the labels are. Orc's orders say how a team's installed jobs survive the switch.
- **Not chosen:** readers that match only the new prefix, and publishing the shared names ahead of the readers (spec
  section 6).
