# 0201: Tao checks take a build slot

- **Date:** 2026-12-23
- **Status:** accepted
- **Who decided:**
  - Orc-Dan approved the change (#45708) on creator's BUG #45676, and added the test threads (#45763);
  - Coord-buildq built it (order cctao-check-slotted) and asked for these lines (#46080), at Kong's request;
  - the designer wrote the spec lines.

## What changed in the spec

- **`zone/docs/build-queue.md`, "What it is":**
  - `cctao check` is a gated call, like a build. A cargo call nested inside it runs on that one ticket.
  - The information forms (`--version`, `-V`, `--help`, before any `--`) run at once.
  - The real `cctao` is the first on `PATH`, then `~/.local/bin/cctao`, never a `codeteam-slot` wrapper.
  - A call that joins a job gets the job's stdout and stderr byte for byte, and its exit, for every tool.
  - An identical `cctao` call joins a job that is queued or already running. Identical means the same worktree,
    working directory, argv and tree fingerprint.
- **`zone/docs/SPEC.md`, environment knobs:** `CODETEAM_JOBS_PER_SLOT` is threads per gated job. It sets
  `CARGO_BUILD_JOBS` and `RUST_TEST_THREADS` for a gated cargo call, each only when the caller has not set it.

## Why

- **The slot.** On Zeta, 22 Tao checks ran at once and left no idle CPU (creator #45764). Orc-Dan had to hold the
  team to one Tao check at a time by hand (#45777). A Tao check costs CPU like a build, so it queues like one, and
  the hand hold ends once this is live.
- **Joining a running check.** Several leads often check the same tree. A Tao check of the same tree, with the same
  arguments in the same place, gives the same answer. So a second run proves nothing new (charter, always true 7), and
  joining the first saves the CPU the slot is meant to protect.
  - The tree fingerprint and the working directory are part of the match. Two subfolders, or two different trees, are
    never joined.
  - Other tools keep today's rule and join only a queued job. A build's side effects (target folders, caches) make
    "the same answer" less certain there.
- **Test threads.** A gated `cargo test` ran as many test threads as the machine has cores, whatever the slot's job
  count. So one slot could take the CPU of several. `RUST_TEST_THREADS` now follows the same per-slot number as
  `CARGO_BUILD_JOBS`. A caller that sets either keeps its own value.

## Options not taken

- **Leaving Tao ungated and keeping the hand hold.** That costs a message round per check, and it fails as soon as
  one session forgets the hold.
- **Joining every tool's running job.** That was not asked for, and a build that writes a shared target folder is not
  a pure function of its tree.
