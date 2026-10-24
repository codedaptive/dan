# Handoff: codeteam v1 (the live teams), 2026-10-24 05:15 CDT

Read this first when resuming work on codeteam v1 and the teams it runs. The v2 (herdr) project has
its own handoff: `scratchpad/HANDOFF-CODETEAM-V2-2026-10-24.md`. The older handoff is
`scratchpad/HANDOFF-2026-10-23.md`.

## The teams right now

| Team | State | Running sessions at 05:15 | Tracker |
|---|---|---|---|
| team-moot | Running the zone test-migration mission since 10-24 00:18 | 27 of 45: Orc-Moot, Kong, Nagatha, Designer-Moot and 23 lanes | `scratchpad/BUILD-REBUILD.md` (step 5) and `scratchpad/rebuild/TEST-MIGRATION-MISSION.md` |
| team-aimodel | Relaunched 10-24 01:01 (Bob: safe to restart) | 5 of 5 | `scratchpad/TEAM-UPGRADE.md` step 1 |
| team-bench | Relaunched 10-24 01:17 on the modern layout | 4 of 4 | TEAM-UPGRADE step 2 |
| team-forge | Lanes set up 10-24 02:55; staff running; only the tooling lane has work | 5 of 9: Orc-Forge, Designer-Forge, Kong, Nagatha, tooling | TEAM-UPGRADE step 3 |
| team-fulcrum | Created 10-24 02:10, verified, NOT launched | 0 of 12 | TEAM-UPGRADE step 4 |

- **No HALTED files remain.** v1 cron runs over `teams/*.toml`, so team-fulcrum is in it too. With no
  mail, nothing starts there. v2 manifests live in `v2/teams/` and stay out of cron.
- **The moot lane cap is being exceeded.** 23 lanes are awake against a cap of 16. The likely cause is
  Orc-Moot's `codeteam launch`, which bypasses the cap (v2 found and fixed the same thing; v1 has not
  been changed). `scratchpad/wake-moot.log` also shows "MootProductIdentity: make warm exit 2".

## What happened on 10-23/24 (v1 work)

1. **The build rebuild landed** (BUILD-REBUILD steps 1-5):
   - `rebuild/build-system` was fast-forwarded onto exchange as 5094776393 and pushed.
   - All 40 `lane/<lane>` branches were reset to exchange, here and on GitHub. Their old tips are in
     `saved/lanes-before-reset-2026-10-24.bundle` and `.txt`. 30 lanes lost nothing; 10 had unlanded
     work, listed in `saved/lanes-before-reset-2026-10-24-UNLANDED.md` (146 files).
   - Bob's rule: those 10 lanes review their saved work only AFTER their test migration lands, then
     decide with Orc-Moot whether to recover it or redo the work. Orc-Moot was told.
   - 40 zone worktrees were cut fresh. The mission was approved by Bob and dispatched to all 40 lanes
     at 00:18.
   - By 05:00, 22 zones had pushed their test-migration feature to exchange.
   - The Swift build: xcodebuild with the shared compile cache (`MOOT_SWIFT_XCODE=1`,
     `scripts/moot-test-xcode.py`, cache at `~/Library/Developer/moot-compilation-cache` with a 40G
     cap). It fails loudly instead of falling back to `swift test`. DerivedData is per worktree.
   - Rust uses sccache through `codeteam/bin/sccache-wt/sccache` (`~/.cargo/config.toml`). `make warm`,
     `make test-shape` and `make test-times` exist.
   - The Mootx01-App build's encoder-model step is OFF (`MOOT_APP_FETCH_ENCODER=1` re-enables it). No
     working model exists: the 10-02 model is broken and the old one doesn't load. `release.yml` still
     fetches the model.
2. **Codeteam changes, all with tests** (145 v1 tests, 37 zone-guard tests):
   - **Branch rule:** `kept_branches` per team (base, exchange and integration for factory teams,
     lanes, and the manifest's `branch_keep`; moot keeps `stable/1.0.x`). The hourly sweep deletes
     landed `worktree-*` and `unit/*` branches here and on GitHub: landed by ancestry, by a
     `Worktree:` trailer, or by content, which catches squashed units. `codeteam sweep-branches
     [--dry-run]`.
   - **Zone guard:**
     - `owns` count as a lane's zone (CODETEAM_OWNS).
     - Whole-repo lanes are walled off from other lanes' folders: they can run and build anything but
       not edit there. That now includes moot's tooling lane.
     - `moot-test-xcode.py`, `test-times.py` and `swift-test-xcode` on another zone are refused.
     - The orchestrator name and rule text follow the team.
     - `$CODETEAM_BIN` is used for say and compact-now (v2 sets it; v1 falls back).
   - **Settled-by-spec flow** (Bob, from Designer-Moot's draft) is in the role templates:
     - Lanes check the documents, then send Orc a recommendation with `file:line` citations.
     - Orc confirms or amends it into `team/settled.md`, using the new `{{settled}}` placeholder.
     - Only what no document settles goes on, to the designer, or to `questions.md` with `checked:`.
     - Every team has `team/settled.md`; moot's had 7 entries at 05:00.
   - **Smaller additions:**
     - a lane's `test` key becomes its ZONE_TEST;
     - `root_links` go beside every worktree codeteam makes (fulcrum's `moot-pin`, forge's
       `mootx01-ce-sdk`);
     - `zone-tool`'s ZONE_KEY_DIRS puts outside checkouts into the test-record key;
     - `bin/swift-test-xcode` is codeteam's copy of moot's helper, for non-moot teams;
     - `zone.mk` warm-build falls back to it;
     - role files name their walls.
3. **Team upgrades** (TEAM-UPGRADE.md):
   - **aimodel:**
     - Keeps its 4 job lanes (Bob).
     - lab-discipline.md gained a Tests section (Bob's test flow and the 5-second rule).
     - Branches were cleaned: 13 landed deleted; 3 saved in
       `saved/aimodel-branches-before-cleanup-2026-10-24.bundle` and deleted; main and lane/testing
       pushed.
     - `MOOT_SWIFT_XCODE=1` is set for builds of its moot pin.
     - Orc-Aimodel's task: build a reusable test-timing command.
   - **bench:**
     - harness got a zone: `harness-public`, owning its lane guide, the run book, JUDGE_PHASE.md and
       `scripts/judge*` (Bob).
     - artifactMaintenance and benchmarking are job lanes, walled off from harness.
     - Own rules: bench-discipline.md plus catalog rules; moot's old copies retired to
       `rules-retired-2026-10-24`.
     - Zone-guard hooks, the `bilby-bench` agent, a 300k window, and `ZONE_TEST` set to
       `make -C harness-public test`.
     - Harness's request: test shape and times. Swift caching comes later, after the moot pin passes
       5094776393, using the pin's helper.
   - **forge:**
     - Designer-Forge's lanes proposal (`forge/docs/drafts/FORGE_TEAM_LANES_PROPOSAL.md`) was approved
       except ruling 3: ObservationKit stays, held by CodeGraphKit, until the specs are reviewed.
     - 5 lanes: ForgeCore, ForgeApp (the 16 targets), AnvilKit, CodeGraphKit, tooling. Kong and
       Nagatha were added.
     - The `mootx01-ce-sdk` root link; catalog agents installed; `skippy-orchestrate` copied into
       `forge/.claude/agents`, where a sync may remove it.
     - Its write-scope hook allows `~/devlop/team-forge` (forge commit f0f789b5).
     - Bob's three missions, in order, after tooling adds `make test-one/build-one DIR=<zone>`:
       (1) SPEC and INTERFACE per zone, (2) test normalization, (3) a full comment sweep and fix.
       Orc-Forge has the order.
     - GitHub backup stays off until the cleanup.
   - **fulcrum:**
     - A team per package: FulcrumKit, SpineKit, MindKit, FulcrumAI, FulcrumIntents,
       FulcrumBalanceUI, FulcrumMacOS, FulcrumIOS, plus tooling; Kong and Nagatha.
     - Swift through `swift-test-xcode`.
     - The local `~/devlop/fulcrum` was 348 commits behind GitHub, so develop became origin/develop
       plus bbac6eed4, which stops tracking the repo-top `.claude`. All branches were pushed.
     - MOOT pin 53c62ab074 (moot develop/1.1.x on 09-11, chosen by date and proven by build). The
       Package.swift citation (d9ec076ac) is outdated.
     - MindKit passes 45/45; FulcrumKit builds with some test failures.
     - Bob said never to test codeteam on the real fulcrum; it's too important.
4. **Moot push:** Designer-Moot was asked to put "MCP push support in moot" on moot's ledger of planned
   work. The purpose is moot as the messaging layer through QueueKit, for v2 and forge.

## Waiting on Bob

1. **forge cleanup go/no-go.** Everything is bundled (`saved/forge-before-cleanup-2026-10-24.bundle`
   plus a refs .txt). The list of unlanded work is `saved/forge-unlanded-commits-2026-10-24.md`; the
   substantial one is the 08-06 `claude/fable-handoff` branch (Foreman GUI, libghostty, harnesses).
   Choices: delete as planned, or have Designer-Forge check that branch against develop first. After
   the cleanup: `backup = true` for forge.
2. **fulcrum's first work** (suggested: a test baseline like moot's; FulcrumKit's failures first).
3. **The Rust sccache cap** (200 GB now).
4. **Later:**
   - `git config --unset gc.auto` on the moot repo once the rebuild is done (Bob: off until then).
   - Remove the throwaway worktrees `team-moot/rebuild/{cache-b,cache-c,cache-d,warm-test}` (and
     `build-system` once it is no longer needed).
   - The roles and models discussion. The proxy role-routing work belongs to another session.

## Open technical items

- **Lane cap bypass by `codeteam launch`** in v1 (above). The v2 fix: launch only asks and the loop
  enforces the cap.
- **Moot pins** for aimodel and bench are old integration commits. They get the new build system only
  after Nagatha promotes exchange to integration and the pins are refreshed (`codeteam repin`).
- **Kong did not review** the rebuild's landing on exchange; Bob gave the go.
- **The CE leaks Backporter found** (FactExtractionKit kgf-model-lab paths, a MootProductIdentity
  `workcrews/` path, `/Users/someone/` in two tests) are in the mission for those zones.

## Where things are

- **codeteam repo:** `~/devlop/codeteam` (`bin/codeteam`, `bin/zone-tool`, `bin/swift-test-xcode`,
  `share/claude-hooks/zone-guard.py` and `worktree-create.py`, `roles/`, `zone/zone.mk`,
  `teams/*.toml`, `tests/run.sh`, `tests/zone-guard.sh`).
  - Run the tests: `bash tests/run.sh` (about 8 min under load) and `bash tests/zone-guard.sh`.
- **Agent catalog:** `~/dev_docs/simple-machines-docs/shared/agent_catalog`.
  - Install with `make install DEST=<team>/team/claude/agents` and
    `make install-rules TEAM=<team folder>` (the latter replaces a team's rules; aimodel, bench and
    forge have their own).
- **moot repo:** the bare repo is `~/devlop/.repos/mootx01-ee.git`; exchange is
  `team-moot/exchange/mootx01-ee-integration-exchange`; the rebuild branch worktree is
  `team-moot/rebuild/build-system`.
- **Backups and bundles:** `~/devlop/codeteam/saved/`.

## Working with Bob

- Keep messages short and plain.
- Ask one question at a time, with 2-3 sentences of context.
- Align before big changes ("stop bolting into action").
- Never guess about a system you haven't examined.
- Run long jobs in the background, and don't sit polling.
- His rules:
  - Zone lanes stay in their zone.
  - GitHub mirrors the machine, with no leftover branches.
  - The 5-second test rule.
  - The test flow: pre-flight picks and proves the tests, post-flight runs only changed functions'
    tests, the level above trusts the record, and Kong catches lies.
  - Questions are settled from the documents first.
