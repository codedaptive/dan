# Team upgrade: aimodel, bench, forge, fulcrum onto the modern layout and build system

Tracker for this effort. Read it at the start of every session; update it after every step.
Started 2026-10-24 (Bob): "upgrade team-aimodel and team-bench, then forge and fulcrum, to the new
systems. Each one is more diverse from moot, so that's the right order; get them onto the modern team
layout and the better build system."

## Where we are

- Step: survey done (below); waiting on Bob's first decision (aimodel's lanes).
- team-aimodel, team-bench, team-forge: halted (HALTED file), no sessions running. Fulcrum has no team.
- Known constraint (handoff 10-23): "Leave team-aimodel alone: its Training run is not safe to restart."
  To confirm with Bob before aimodel relaunches.

## What "modern" means (what team-moot has now)

| # | Piece | What it is |
|---|---|---|
| L1 | Zones | Each lane owns a set of folders; its role says so; the zone guard refuses edits, builds and tests outside them |
| L2 | Session hooks | zone-guard: 70% context prompt and driven compaction, recover at start, moot note at stop, subagents told their zone |
| L3 | Rules | Catalog rules fitted to the team (moot: zone-discipline, test flow, 5-second rule); no rules from another team |
| L4 | Agents | Catalog agents with the test flow (pre-flight picks and proves tests, post-flight runs only changed ones) |
| L5 | Context window | compact_window sized so lanes do not compact constantly |
| L6 | Wake, cap, HALTED | Lanes wake on mail, at most 16 awake, done lanes swapped out; HALTED stops all cron jobs (codeteam-wide already) |
| L7 | Branch rule | GitHub mirrors the machine; landed branches deleted by the sweep; patrol reports leftovers |
| L8 | Tiers | Factory: lane -> exchange -> integration -> base, with a guard (Kong) and a builder (Nagatha). Lab: lanes push to base |
| L9 | Permissions | Mode that lets lanes do their real work (aimodel needed bypassPermissions for SSH and paid runs) |
| B1 | Rust | sccache through the wrapper (already machine-wide via ~/.cargo/config.toml) |
| B2 | Swift | xcodebuild with the shared compile cache (moot-test-xcode.py), DerivedData per worktree, loud failure instead of swift test |
| B3 | Warm worktrees | make warm: a new worktree arrives built |
| B4 | Test shape and times | One Rust test program per crate, Swift Testing only, make test-shape, make test-times, 5-second rule |
| B5 | Test records | zone-test answers a repeat on unchanged code from its record (content key) |

## The four teams today

| | aimodel | bench | forge | fulcrum |
|---|---|---|---|---|
| Repo | ai-model-lab (2,832 files: 606 py, json data) | moot-ee-bench (1,496: 735 py, 280 swift, 101 rs) | forge (1,150: 515 swift, C) | fulcrum (23,239: 21,687 md, 1,360 swift) |
| Build units | 1 Cargo crate; Python tests `python -m unittest` | 6 Swift packages, 2 crates, 2 pyproject | 7 Swift packages | 12 Swift packages, Fulcrum.xcworkspace |
| Mode | lab | lab | factory (exchange, integration made) | no team |
| Lanes | 4 job lanes, all whole repo: data, training, testing, research | 3 job lanes, whole repo: harness, artifactMaintenance, benchmarking | none | - |
| Hooks (L2) | context, start, stop (no pretool: zone is ".") | none | none | - |
| Rules (L3) | 6 lab rules (moot ones retired 10-23) | 16, moot's | 11 | - |
| Agents (L4) | bilby-lab (10-23) | 18 | 18 | - |
| Window (L5) | 300k | default | default | - |
| Permissions (L9) | bypassPermissions | auto | auto | - |
| Moot pin | pin/aimodel at 8c5965fde0 (old integration) | pin/bench at 6170d1bbdb | - | - |
| Last commit | 10-23 | 10-17 | 09-06 | 08-12 |

aimodel's job lanes cross folders (last 30 days, files touched): training: tests 114, lab 88, shared 65, docs 49,
extractor 38; testing: tests 82, lab 73, shared 47; data: shared 826, tests 72, mini 57, extractor 43. The repo is
organised in job packages (shared, finders, extractor, judge, oracle, lab, tests, mini).

## Findings that affect every team

- The branch rule's kept list is moot's (stable/1.0.x, develop/1.1.x are written into codeteam's sweep and
  branch-audit). Other teams need their own kept list from their manifest before the sweep runs for them.
- The moot pins (aimodel, bench) predate the new build system; MOOT_SWIFT_XCODE only helps them once the pins move
  to a commit that has it (after exchange reaches integration and the pins are refreshed).
- moot-test-xcode.py lives in the moot repo. bench, forge and fulcrum have Swift packages of their own; they need
  the helper too (a copy per repo, or one shared copy in codeteam).

## Decisions

| When | Decision | By |
|---|---|---|
| 2026-10-24 | Order: aimodel, bench, forge, fulcrum | Bob |

## Open questions for Bob (asked one at a time)

1. aimodel's lanes: keep the four job lanes working across the repo, or cut zones by folder like moot?
2. aimodel's training run: is it safe to relaunch the team now?
3. The Swift helper for bench, forge, fulcrum: one shared copy in codeteam, or a copy in each repo?

## Steps

| # | Step | Status | Done means |
|---|---|---|---|
| 0 | Survey | done | This file |
| 1 | aimodel | not started | Its pieces from the table above in place; a lane run proves them |
| 2 | bench | not started | Same |
| 3 | forge | not started | Same |
| 4 | fulcrum | not started | Team created, then same |
