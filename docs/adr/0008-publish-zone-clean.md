# 0008: The landing tool cleans zone folders after each publish

- **Date:** 2026-11-28
- **Who decided:** Bob, through creator (general.log 2026-11-28 19:21, Orc #20746 names it #20742), answering
  Orc-Moot's request of 19:00. Ordered by Orc-Codeteam-jj to land as `publish-zone-clean` (#20744). Written by
  Designer-CodeteamJJ.
- **What changed in the spec:** a new file, `docs/design/SPEC-build-output-clean-2026-11-28.md`:
  - lanes never run a clean, because the landing tool does it;
  - after each G8 publish, every idle zone folder of that team runs the repository's `make clean`, plus
    `make clean-builds` where the Makefile has it;
  - a team with no `clean` target keeps the idle `make zone-clean`;
  - every team keeps the idle `make zone-clean` on open request folders, clean target or not (Orc #20750: it removes
    only build output, and an ended lead's folder can sit for days before `folder-remove`);
  - `folder-remove` deletes the whole request folder, build output and caches included.
- **Why:**
  - Team moot was using 421 GB.
  - The zone guard refused a coordinator's `make clean` in its own zone folder, because the target reaches the whole
    product (Coord-ConvergenceKit, through Orc-Moot), so zone folders' build output could not be cleaned at all.
  - Orc-Moot offered two forms: the coordinator cleans, or the tool cleans. Bob took the second. Disk is the tools'
    job.
- **Not chosen:** letting a coordinator run `make clean` and `make clean-builds` in its own zone folder and request
  folders (Orc-Moot's first form).

## Later

2026-12-01: the clean after each publish is gone (ADR 0039, Bob through creator's hotfix 5). The rest stands.
