# Build-cache work order and tonight's codeteam changes: one plan (2026-10-22 23:10)

Orc-Moot's work order (build-cache-order.md, from the 21:09 REQUEST) is the plan. The codeteam
changes made this evening fit beside it; none duplicates a phase.

| Item | Owner | State | Relation to the work order |
|---|---|---|---|
| Phase 1: sccache, incremental, cargo-guard by age, size cap | tooling (repo) | not started; step 0 numbers not recorded | Q1 answered (b): wrapper and cap in this Mac's ~/.cargo/config.toml, set by codeteam at the halt; the repo keeps the Makefile part (remove CARGO_INCREMENTAL=0 at Makefile:65 and the three scripts) |
| Phases 2-5, test defaults, Rust test timeout in moot-test | lanes | queued | unchanged |
| zone-tool: --cached / --single / --timeout / --key, `make zone-test-one` | codeteam | built, off | complements phase 1: stops repeat runs on an unchanged tree; its timeout covers runs through zone-test only, so moot-test's own Rust timeout is still needed for direct runs |
| Slot reaper (run/slot-timeout) | codeteam | built, off | the "timeout on compile slots" from the compile-load report |
| Test runner role + coder/tester/reviewer rules | catalog | drafted, not installed | the reviewer doctrine item from the compile-load report |
| Reviewer Opus high, mechanical coder Haiku medium, staff high | catalog / moot.toml | drafted | from the models-effort analysis |
| 400k compaction for Orc-Moot and Designer-Moot | codeteam | set; applies at next launch | none |

Two follow-ups the work order creates for codeteam:
- Phase 4 changes the Rust filter: `CARGO_TEST_ARGS="--test <file> <name>"` names nothing in a merged kit.
  The runner template and `make zone-test-one` docs must switch to the new form when the first kit lands.
- Step 0 before-numbers are best taken while the team is halted (quiet machine): cold first build of a fresh
  worktree, a no-content touch rebuild of GeniusLocusKit through `make test-one`, and build-tree disk
  (disk measured into usage/disk-before.txt at 23:05).
