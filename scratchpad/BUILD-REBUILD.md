# Moot build and test rebuild: tracker

Single source of truth for this effort. Read it at the start of every session; update it at
the end of every step and before any handoff. A step is not done without its evidence.

Source design: Bob's "Moot Build & Test: What's Wrong and What Correct Looks Like" (2026-10-22).
Gate evidence: team-moot/design/Orc-Moot/ledger/reports/test-time-findings.md (set H gate, 2026-10-23).

## Where we are

- Current step: 2 (not started)
- System state: all lanes stopped by Bob (2026-10-23 evening). Nothing launches until step 5.
- Stray item: empty branch `build-fix` in the moot repo (points at exchange 401062d926, no
  changes, no worktree). Delete when Bob says.

## Steps

| # | Step | Status | Done means | Evidence |
|---|---|---|---|---|
| 1a | Count what the discard would lose | done | A list, read-only, of every worktree and branch with work not in exchange: lane, branch, commits, files, last change | |
| 1b | Snapshot it, then discard | done | Every un-landed branch saved under a snapshot name; worktrees torn down; Bob has seen the list first | 1b: 96 snapshot branches snap/rebuild-20261023/<lane>/<worktree> (21 with uncommitted work in a commit on the worktree's HEAD; each checked file for file, untracked files included), listed in scratchpad/rebuild/snapshot-2026-10-23.json. 123 worktrees removed (59 lane, 62 request-lead in workcrews, 1 in the shared store, Nagatha's wtH), log remove-2026-10-23.log; free disk 429 GB -> 734 GB. Kept: the repo, exchange, integration, design, portstage/ee-tip, aimodel's pin and throwaway, bench's pin. Lane ledgers, scratchpads and notes kept. 1a: scratchpad/rebuild/unlanded-2026-10-23.json (script count_unlanded.py). 131 worktrees: 21 with real uncommitted changes (119 files; lane bookkeeping files ignored), 82 on commits exchange lacks. 602 branches: 311 without a worktree hold work exchange lacks, most of them old pre-codeteam branches (stream/ 123, codex/ 51, others); branches are not removed, so they need no snapshot |
| 2 | Build the new system in exchange | not started | Every item in the checklist below marked built, with numbers | |
| 3 | Prove it on one zone | not started | One real zone converted: one test program; `make zone-test` runs the zone; a filtered run runs one test; dependencies come from the cache; the guard and test records accept it; before/after times | |
| 4 | Write the zone mission | not started | Mission written from step 3's worked example, with each zone's inventory; Bob has approved it | |
| 5 | Launch; zones migrate their tests | not started | One line per zone below, each done with its evidence | |

## Checklist: nothing forgotten

From the 10-22 design doc (# = its problem number) and today's findings. Each item names the
step that covers it. State on 2026-10-23 is from a read-only check of exchange 401062d926.

| Item | Covered by | State |
|---|---|---|
| #1 External Rust crates once per machine (sccache) | 2 | Mostly done: sccache via codeteam's launch env, 91% Rust hits. Not yet for cargo run outside a codeteam session |
| #1b The cache in the repo itself, not only codeteam's env (Windows builds must keep working) | 2 | Not started |
| #2 One Rust test program per kit | 3, 5 | GeniusLocusKit and LocusKit done (tests/main.rs, autotests off). AriaMcpKit 121 files, PersistenceKit 63, CorpusKit 57 and others not |
| #2b Unit tests in #[cfg(test)] beside the code | 3, 5 | Not checked per zone yet |
| #3 Incremental on for dev and test | done | Off only under CI |
| #4 Age sweep, never wipe the target dir | done | cargo-sweep.sh, 40 GB ceiling, ages 7 3 1 days |
| #5 Swift deps and shared libs stop rebuilding in every package (the gate's ~65 min) | 2 | Not started. Depends on the open decision below |
| #6 Own target dir per worktree, shared cache, no shared lock | done | |
| #7 Disk: one copy of each dependency | 2, then measured | Not fixed: 79% used, 398 GB free |
| #8 DerivedData per worktree for Mootx01-App and Mootx01-Setup | 2 | Not started |
| #9 Swift Testing in non-GUI packages: ModelRuntimeKit 5 XCTest files, FactExtractionKit 1, tools/seed-generator 6 | 5 | Not started |
| #10 Agents stay within scoped builds | done | Zone guard (codeteam 6556796) |
| Gate warm start: the gate runs from existing builds, not a fresh worktree | 2 | Not started |
| apps/mootx01 Swift test hang: tests done in 9 s, process idles to the 900 s kill | 2 | Not started |
| Slow-test report: lists every test over the limit with its time (Swift prints times; Rust needs cargo-nextest, not installed) | 2 | Not started |
| Per-test time limit as a standing rule | 4 | Waiting on Bob (5 s proposed) |
| Hunt in every zone: shared waits (CorpusKit 39.7 s / 80.4 s / 18.5 s groups), oversized setups (SynapseKit 10,000 records, LocusKit 2,000 items), real timeouts (minisign 11.5 s), tests over a minute (about 20 Rust, e.g. percentiles_use_nearest_rank_not_interpolation) | 4, 5 | Not started |
| Test flow (Bob 2026-10-23): pre-flight picks and proves the tests; coder uses them; post-flight runs only the changed functions' tests; levels above trust; Kong catches lies. No full-suite re-runs per step | 4 | Not started (agent catalog request flow) |
| Test records keyed to content, not commit | done | codeteam a34a07e |
| Branch rule (Bob): GitHub mirrors the machine; idle = only stable/1.0.x, develop/1.1.x, exchange, integration, lane/*, (pins) plus work in progress. One-time cleanup handed to Backporter: scratchpad/rebuild/branch-cleanup/BRANCH-CLEANUP-2026-10-23.md | Backporter | Done by Backporter 2026-10-23: 46 branches on both sides at the same commits; 461 local + 24 GitHub deleted; bundle saved/branches-before-cleanup-2026-10-23.bundle verifies (398 branches; all 21 uncommitted-work snapshots checked inside it); names and commits in saved/refs-before-branch-cleanup-2026-10-23.txt. gc.auto still 0 |
| codeteam deletes a feature's branches (here and on GitHub) when its work lands, and request leads' worktree-agent-* branches when their work is squashed | before 5 | Not started |
| The 70% prompt is not sent as an inbox message (it woke sleeping lanes) | before 5 | Not started |
| Tags: 169 local, 41 on GitHub (128 look like CE prerelease tags from the ce remote) | Bob | Decided: leave tags alone; the rule is for branches |
| CE leaks on develop (Backporter): kgf-model-lab paths in FactExtractionKit and its kgf acceptance tests; workcrews/ in a MootProductIdentity test; /Users/someone/ in InstallKeyCustodyTests; benchmark-ee in the Makefile. Fine in EE, must be fixed before the next CE stage | 5 (the zones), Makefile in 2 | Open |
| Compile slots and thread use per run (4 slots, each run up to 18 threads) | after 2 | Deferred by Bob: changes with the rebuild |

## Decisions

| When | Decision | By |
|---|---|---|
| 2026-10-23 | The work is done here (not through moot's tooling lane); the system stays down until it is fixed | Bob |
| 2026-10-23 | Discard work not landed in exchange; build the new system in exchange; prove it on one zone; then zones migrate (migrate, not reinvent) and hunt slow tests | Bob |
| 2026-10-23 | Test flow as above | Bob |
| 2026-10-23 | Swift shared libraries: automatic (kits build against the library code in their worktree; a changed library rebuilds once and is reused). Safer for agents than a publish step | Bob |
| 2026-10-23 | Per-test time limit: 5 seconds, over it needs a stated reason | Bob |
| 2026-10-23 | Step-3 proof zone: CorpusKit | Bob |
| 2026-10-23 | Un-landed work is kept as named snapshot branches (not git stash) for later cherry-picking; test changes are better redone in the new shape | Bob |
| 2026-10-23 | Step 1b approved and done; branch cleanup (602 branches) happens in a separate session, which must keep every snap/ branch | Bob |
| 2026-10-23 | gc.auto stays 0 on the moot repo until the rebuild is done | Bob |
| 2026-10-23 | Tags are left alone; the mirror rule covers branches only | Bob |
| 2026-10-23 | All four teams halted; HALTED now stops every codeteam cron job (7d28f62). Before relaunch: the 70% prompt must not be sent as an inbox message (it woke sleeping lanes) | Bob / found |

## Open questions for Bob



## Zone migration (step 5)

One line per zone, filled in when the mission goes out.

| Zone | Rust test programs before / after | XCTest files | Slow tests before / after | Status | Evidence |
|---|---|---|---|---|---|
