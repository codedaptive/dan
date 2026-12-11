# 0039: A publish no longer cleans zone folders

- **Date:** 2026-12-01
- **Who decided:** Bob, 2026-12-01, through creator's hotfix 5 (caa38a00, "publish: no make clean of every zone folder
  after a publish (Bob 2026-12-01, creator hotfix 5)"), announced in creator's throughput fast pass (General
  2026-12-01 14:45). Kong asked for the spec change that supersedes ADR 0008 (General 14:48). Written into the spec by
  Designer-CodeteamJJ.
- **What changed in the spec:** `docs/design/SPEC-build-output-clean-2026-11-28.md`:
  - §2: a publish cleans nothing. Zone folders keep their build output across a publish, and the landing tool runs no
    `make clean` and no `make clean-builds` after one. The idle clean (§4) is the only clean of a zone folder.
  - §3 item 1 no longer says that `make clean` runs in zone folders after a publish.
- **Why:** moot's publish step ran about three hours doing the clean, and the clean threw away warm build output, so
  the next build of every zone ran cold.
- **What it replaces:** ADR 0008's clean after each publish. The rest of ADR 0008 stands: lanes never clean, every
  team keeps the idle clean on its zone and request folders, and `folder-remove` deletes the whole folder.
