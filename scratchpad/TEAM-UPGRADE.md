# Team upgrade: aimodel, bench, forge, fulcrum onto the modern layout and build system

Tracker for this effort. Read it at the start of every session; update it after every step.
Started 2026-10-24 (Bob): "upgrade team-aimodel and team-bench, then forge and fulcrum, to the new
systems. Each one is more diverse from moot, so that's the right order; get them onto the modern team
layout and the better build system."

## Where we are

- Step 1 (aimodel) done 01:01. Step 2 (bench) done 01:17. Step 3 (forge): set up, Designer-Forge working out the
  lanes with Bob (01:28). Step 4 (fulcrum): team created and verified (02:10); not launched (no mission yet).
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
| 2026-10-24 | aimodel keeps its four job lanes working across the repo; it gets every other piece | Bob |
| 2026-10-24 | aimodel safe to restart; relaunched 01:01 with the resume + test-timing request to Orc-Aimodel | Bob |
| 2026-10-24 | forge: Designer-Forge works out the lanes with Bob; everything else now | Bob |
| 2026-10-24 | fulcrum: a lane per package and app (9 zones + tooling), moot's exchange -> integration flow | Bob |
| 2026-10-24 | The Swift helper for non-moot teams: one copy in codeteam (bin/swift-test-xcode) | Bob |
| 2026-10-24 | fulcrum: stop tracking the repo-top .claude, so every session gets the team's setup | Bob |
| 2026-10-24 | bench: harness gets a zone (guard on); artifactMaintenance and benchmarking stay whole-repo job lanes, walled off from harness's files | Bob |

## Open questions for Bob (asked one at a time)

1. (decided 10-24: keep job lanes)
2. (decided 10-24: safe; relaunched)
3. (decided 10-24: one copy in codeteam, bin/swift-test-xcode; moot keeps its own)

## Steps

| # | Step | Status | Done means |
|---|---|---|---|
| 0 | Survey | done | This file |
| 1 | aimodel | done (relaunched 10-24 01:01) | Its pieces from the table above in place; a lane run proves them |

### Step 1, aimodel: done so far (10-24)

- L7: codeteam's kept list is per team now (kept_branches: base, exchange and integration for factory teams,
  lane branches, manifest branch_keep; moot.toml branch_keep = stable/1.0.x). The sweep also counts a unit as
  landed when its lane or the target holds its version of every file it changed (units land by squash).
  aimodel: 13 landed unit branches to delete here and on GitHub; 3 others outside the rule (not codeteam's
  kind, reported): backup/pre-large-file-strip-2026-10-11, mini-status (its content is in main), p1/key-and-actors
  (93 commits, 10-11, not landed). main is 8 and lane/testing 2 commits ahead of GitHub.
  Done 00:59: the 13 deleted here and on GitHub by the sweep; the 3 others saved in
  saved/aimodel-branches-before-cleanup-2026-10-24.bundle (+ .txt with their commits), then deleted; main and
  lane/testing pushed (fast-forward). branch-audit aimodel: clean, 22 = 22 (main, 4 lanes, 17 checked out).
- L3/L4 test flow: lab-discipline.md gains "Tests" (pre-flight picks and proves, coder uses, post-flight runs only
  the changed functions' tests, levels above trust; the 5-second rule fitted to python -m unittest; a test never
  calls a paid model or a host; test times from the apparatus). Backup saved/aimodel-lab-discipline-before-tests-2026-10-24.md.
- B2: aimodel.toml and bench.toml [env] MOOT_SWIFT_XCODE=1 for builds of the pinned MOOT (effective once the pins
  reach a commit with the new system).
- Not done: L4 agents. aimodel's subagents are the 10-14 legacy set (smythe5, adams5, ...); the rule above carries
  the test flow to them. Python test timing: the lab builds its own apparatus (its Rule 4), as a relaunch task.
- Relaunched 01:01: HALTED removed (saved/HALTED-team-aimodel-removed-2026-10-24), Orc-Aimodel fresh, request posted:
  resume lanes from their notes, the Tests section, the branch changes, and one task: a reusable test-timing
  command, then slow tests fixed or given their reason.
| 2 | bench | done (relaunched 10-24 01:17) | Same |

### Step 2, bench: done so far (10-24)

- Zone guard, general (codeteam): a lane's `owns` (extra files or globs) count as its zone (CODETEAM_OWNS); a
  whole-repo lane on a team where other lanes own folders is walled off from them: it runs and builds anything,
  edits anything but those (bench's job lanes; moot's tooling lane is now walled off from the 39 zones too). Rule
  text and orchestrator name follow the team (moot's words unchanged). Role files name the walls. 35 guard tests.
- bench.toml: harness path = harness-public, owns = its lane guide, BENCHMARK_RUN_BOOK.md, JUDGE_PHASE.md,
  scripts/judge* (from 30 days of harness's commits); lane_coder = bilby-bench; compact_window 300k; ZONE_TEST =
  make -C harness-public test (make zone-test with the test record). Permission mode left at auto (no record of
  refusals found). Backup saved/bench.toml-before-upgrade-2026-10-24.
- team.json: harness re-read from the manifest; its session now starts in harness-public (provisioned, trusted).
- Rules: moot's 16 old copies moved to team/claude/rules-retired-2026-10-24; now bench-discipline.md (new: lanes and
  walls, public/private by path, the pin read-only, paid runs, the test flow and 5-second rule, results), compaction
  (bench), blast-radius (Orc-Bench), and the catalog's comment-fidelity, gate-procedures, house-style,
  no-regex-structured-files, versioning, swift.
- Hooks: the five zone-guard hooks added to team/claude/settings.json (backup saved/bench-settings-before-zoneguard-2026-10-24.json).
- Agent: agents/bilby-bench.md (from bilby-lab: the bench's doctrine, harness Makefile, receipts, rg search order).
- Branches: 1 landed unit deleted; main and lane/artifactMaintenance pushed (fast-forward); audit clean.
- Build: Rust through sccache already (machine-wide). Swift: the harness Makefile calls swift build/test itself;
  moving it onto the shared compile cache is the harness lane's work, with the helper from the pinned MOOT's
  scripts/moot-test-xcode.py once the pin is past 5094776393 (no second copy).
- Relaunched 01:17: HALTED removed, Orc-Bench fresh, request posted (what changed; resume; harness: test shape,
  times, 5-second rule; Swift cache later). Orc-Moot told the tooling lane is now walled off from the zones.
| 3 | forge | lanes set up, staff running; cleanup waits on Bob's go | Same |

### Step 3, forge (10-24)

- Bob: Designer-Forge proposes the lanes with him; everything else now.
- Done: the five zone-guard hooks in team/claude/settings.json (backup saved/forge-settings-before-zoneguard-2026-10-24.json);
  rules/test-flow.md (Bob's flow, 5-second rule, the full suite stays the merge gate run once); forge.toml 300k window.
  Forge's own rules (from forge/.claude) left as they are: forge governs them (CLAUDE.md, ADRs).
- Branches: 40 here, 22 outside the rule (claude-*/..., worktree-wf_*, v05a, ...); the hourly sweep deletes the 14 landed
  worktree-wf_* here. GitHub untouched (backup = false). Pre-codeteam worktrees under .forge/worktrees (Forge's own mission
  worktrees) and forge-worktrees left alone. All of it is in Designer-Forge's request (repo cleanup is its job).
- HALTED removed; Designer-Forge launched fresh 01:28 with the request: lanes, cleanup, GitHub mirror (backup = false),
  and whether local builds move to xcodebuild with the shared compile cache (forge's CLAUDE.md says SwiftPM only).
- 02:55: Designer-Forge's proposal (forge/docs/drafts/FORGE_TEAM_LANES_PROPOSAL.md) approved by Bob except ruling 3
  (ObservationKit stays, held by CodeGraphKit, until the specs are reviewed). forge.toml: 5 lanes (ForgeCore, ForgeApp with the
  16 targets, AnvilKit, CodeGraphKit, tooling) with the proposal's owns; Kong + Nagatha; lane_coder bilby-zone; root link
  mootx01-ce-sdk beside every worktree; ZONE_TEST swift test for package zones, make test-one DIR=<zone> for the two
  root-package zones (tooling adds the target). Catalog agents installed into team/claude/agents; skippy-orchestrate copied
  into forge/.claude/agents (Orc-Forge runs there; a sync may remove it). rules: zone-discipline (fitted), test-flow fixed
  for root-package zones. forge Hooks/write-scope.sh allows ~/devlop/team-forge (f0f789b5); exchange/integration at it.
  init: 5 lane worktrees. Staff launched (Orc-Forge, Kong, Nagatha; Designer-Forge running). Orc-Forge's request: tooling
  first (zone targets, then the xcodebuild proof), then Bob's three missions for every code zone: 1 SPEC and INTERFACE,
  2 test normalization, 3 full comment sweep and fix.
- Cleanup prepared, not done: 4 snapshots (snap/cleanup-20261024/*), bundle saved/forge-before-cleanup-2026-10-24.bundle
  (122 MB, 35 heads) + forge-refs-before-cleanup-2026-10-24.txt; list for Bob saved/forge-unlanded-commits-2026-10-24.md.
| 4 | fulcrum | created, verified; not launched | Team created, then same |

### Step 4, fulcrum survey (10-24)

- ~/devlop/fulcrum (develop, idle since 08-12; worktree fulcrum-ai-labs on ai-labs, same date). No team, no manifest.
- Packages: FulcrumKit 486 files, FulcrumIOS 409 (app), FulcrumMacOS 252 (app), SpineKit 209, FulcrumAI 47, MindKit 38,
  FulcrumIntents 37, FulcrumBalanceUI 12; scripts (4 small packages); Fulcrum.xcworkspace; docs 1,741 md; vault-moot
  19,606 md (a memory vault); .claude 377 files. 60 branches, 4 worktrees.

### Step 4, fulcrum: done (10-24 02:10)

- teams/fulcrum.toml: factory (lane -> exchange -> integration -> develop), 9 lanes with role zone: FulcrumKit, SpineKit,
  MindKit, FulcrumAI, FulcrumIntents, FulcrumBalanceUI, FulcrumMacOS, FulcrumIOS (apps: their own zone test, xcodebuild
  build with the cache and DerivedData per worktree), tooling (whole repo, owns scripts, Makefile, Fulcrum.xcworkspace);
  Kong (exchange), Nagatha (integration); 300k windows; team .claude seeded from team-moot's (zone-guard hooks, catalog
  agents and rules; rules fitted: Orc-Fulcrum, team-layout rewritten, toolchain-make/rust/swift set aside in
  team/claude/rules-not-for-fulcrum, zone-discipline's test commands made fulcrum's).
- codeteam: bin/swift-test-xcode (moot's helper, generic names, DerivedData/swift-test, same shared cache); a lane's `test`
  becomes its ZONE_TEST; root_links go beside every worktree codeteam makes (fulcrum's packages reach ../../moot-pin);
  zone.mk's warm-build falls back to codeteam's helper; the guard knows the helper (37 guard tests, 145 codeteam tests).
- Found: ~/devlop/fulcrum was stale. Its develop had one local commit from 08-12 (57d21e195, .claude/settings.json only)
  and lacked 348 commits on GitHub (origin/develop, last 09-12 by SARC-1). Fixed: develop = origin/develop + one commit
  bbac6eed4 that stops tracking the repo-top .claude (/.claude/ in .gitignore; files stay on disk; zone folders keep
  theirs). The base checkout moved there with reset --keep (its untracked files and .claude kept); 57d21e195 dropped
  (its one-line change is still in the on-disk .claude). exchange, integration and the 9 lane branches at bbac6eed4,
  here and on GitHub (exchange and integration force-updated: init had pushed them minutes before at the stale commit).
- MOOT pin: origin/develop's FulcrumKit/Package.swift cites d9ec076ac (08-12), but its code needs newer MOOT: SpineKit
  calls renameSchemaKit / SchemaKitRenameOutcome (moot 87a4a2b13e, 09-04) and FulcrumKit uses SynapseKit (fulcrum feddae096,
  09-11, "adopt current dependencies"; the citation was not updated). Pinned to 53c62ab074, moot develop/1.1.x on 09-11
  (chosen by date, proven by build): team-fulcrum/moot/current
  (branch pin/fulcrum in the moot repo), linked as moot-pin beside the base checkout (~/devlop/moot-pin), exchange,
  integration, every lane folder and its requests/.
- Checked: make zone-test in a fresh MindKit worktree through the helper and the shared cache: 45/45 (on d9ec076ac SpineKit
  did not compile, see above; on 53c62ab074 45/45 in 177 s). FulcrumKit: builds, and its tests run under xcodebuild
  (1,731+ tests so far, at least 9 issues in two runs): its baseline, the FulcrumKit lane's to read first.
- zone-tool: ZONE_KEY_DIRS (fulcrum: ../moot-pin) puts the pin's commit into the test-record key, so a repin makes old
  records stale (found: a FAIL recorded on the old pin blocked the rerun).
- Not done: launch (Bob to say what fulcrum's first work is); Orc-Fulcrum runs on fulcrum's own .claude in the base
  checkout (its own agents, skippy-orchestrate present).
