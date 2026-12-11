# 0006: Incremental Rust builds only in zone folders

- **Date:** 2026-11-28
- **Who decided:** Bob, through creator #20695 (general.log 2026-11-28 18:06). It was ordered by Orc-Codeteam-jj
  (#20698), to buildq (`request-folder-no-incremental`) and land (`landing-no-incremental`). Written by
  Designer-CodeteamJJ.
- **What changed in the spec:** a new file, `docs/design/SPEC-cargo-incremental-2026-11-28.md`:
  - zone-folder builds take the manifest's `CARGO_INCREMENTAL`;
  - request-folder builds and every landing build run with 0;
  - the existing `incremental/` caches in `jj-integration` and open request folders are cleared once.
- **Why:**
  - Evidence from team-tessera, 2026-11-28. Cloning the build output works, but each request folder still wrote 0.2
    to 10 GB of new output after the cut, about 42 GB across 9 folders. resolve-d3-js alone wrote 10.1 GB in 42,770
    files.
  - Most of that output was fresh incremental sessions, which a folder that is built a few times and then removed
    never reuses.
  - `jj-integration`'s build output was 42 GB, and 23.5 GB of it was `debug/incremental`.
- **What it replaces:** item 31 of creator #20142, under which a landing build took the manifest's value for this key.
  That held in no spec.
