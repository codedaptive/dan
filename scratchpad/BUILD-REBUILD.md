# Moot build and test rebuild: tracker

Single source of truth for this effort. Read it at the start of every session; update it at
the end of every step and before any handoff. A step is not done without its evidence.

Source design: Bob's "Moot Build & Test: What's Wrong and What Correct Looks Like" (2026-10-22).
Gate evidence: team-moot/design/Orc-Moot/ledger/reports/test-time-findings.md (set H gate, 2026-10-23).

## Where we are

- Current step: 5 (launched 2026-10-24 00:17). Bob approved the mission; rebuild/build-system fast-forwarded onto exchange
  (5094776393, pushed); all 40 lane/<lane> reset to exchange here and on GitHub (old tips: saved/lanes-before-reset-2026-10-24.bundle
  and .txt; 30 lanes had nothing unlanded, 10 had: AriaLexiconLib 1 file, AriaMcpKit 5, EstateEncryption 11, GeniusLocusKit 19,
  NeuronKit 37, PersistenceKit 24, SubstrateLib 14, SynapseKit 16, VaultKit 10, mootx01 9); 40 zone worktrees cut fresh and
  provisioned; make warm in a fresh CorpusKit worktree: exit 0 in 63 s. team-moot HALTED removed (aimodel, bench, forge stay halted).
  Staff launched fresh (Kong, Nagatha, Perkins, Designer-Moot). Mission posted to Orc-Moot (copy in its ledger/reports);
  Bob is restarting Orc-Moot fresh (it ran since 10-23 08:05); /tmp/orc-restart.sh relaunches it and re-sends the mission.
- Bob 10-24: the ten lanes' unlanded work is reviewed only AFTER each lane's test migration lands; the lane and Orc-Moot
  decide together to recover it or redo the prior mission's work. List: saved/lanes-before-reset-2026-10-24-UNLANDED.md
  (146 files). In the mission file; Orc-Moot told 00:22 to send each review request when that lane's migration lands.
- Orc-Moot restarted fresh 00:18 (Bob closed the old one); the old session had already sent all 40 requests at 00:18.
- Noted: a SwiftPM manifest read leaves an 8 KB .build marker (CACHEDIR.TAG) in the package folder; ignored by git, no build output.
- `build-fix` was deleted in Backporter's cleanup.

## Steps

| # | Step | Status | Done means | Evidence |
|---|---|---|---|---|
| 1a | Count what the discard would lose | done | A list, read-only, of every worktree and branch with work not in exchange: lane, branch, commits, files, last change | |
| 1b | Snapshot it, then discard | done | Every un-landed branch saved under a snapshot name; worktrees torn down; Bob has seen the list first | 1b: 96 snapshot branches snap/rebuild-20261023/<lane>/<worktree> (21 with uncommitted work in a commit on the worktree's HEAD; each checked file for file, untracked files included), listed in scratchpad/rebuild/snapshot-2026-10-23.json. 123 worktrees removed (59 lane, 62 request-lead in workcrews, 1 in the shared store, Nagatha's wtH), log remove-2026-10-23.log; free disk 429 GB -> 734 GB. Kept: the repo, exchange, integration, design, portstage/ee-tip, aimodel's pin and throwaway, bench's pin. Lane ledgers, scratchpads and notes kept. 1a: scratchpad/rebuild/unlanded-2026-10-23.json (script count_unlanded.py). 131 worktrees: 21 with real uncommitted changes (119 files; lane bookkeeping files ignored), 82 on commits exchange lacks. 602 branches: 311 without a worktree hold work exchange lacks, most of them old pre-codeteam branches (stream/ 123, codex/ 51, others); branches are not removed, so they need no snapshot |
| 2 | Build the new system in exchange | built on rebuild/build-system, not yet landed on exchange | Every item in the checklist below marked built, with numbers | See "Step 2 as built" and "Step 2, finished" below |
| 3 | Prove it on one zone | done (CorpusKit) | One real zone converted: one test program; `make zone-test` runs the zone; a filtered run runs one test; dependencies come from the cache; the guard and test records accept it; before/after times | |
| 4 | Write the zone mission | drafted, waiting on Bob | Mission written from step 3's worked example, with each zone's inventory; Bob has approved it | |
| 5 | Launch; zones migrate their tests | launched 2026-10-24 | One line per zone below, each done with its evidence | |

## Step 2 plan (for Bob's review; nothing built yet)

Facts it rests on (read 2026-10-23 from exchange 401062d926):
- Rust: every worktree's Makefile exports `CARGO_TARGET_DIR=<worktree>/cargo-target`. The machine's
  `~/.cargo/config.toml` sets `rustc-wrapper = /opt/homebrew/bin/sccache` (ruling R-262). sccache counts
  CARGO_TARGET_DIR in its hash, so a plain cargo run never reuses another worktree's compile; codeteam
  sessions use a wrapper that drops it (`codeteam/bin/sccache-wt/sccache`), 91% Rust hits.
- Swift: 54 packages; they use each other by path (CorpusKit names 12), plus 5 external packages.
  `scripts/moot-test` runs `cd <package> && swift test`, so each package compiles its whole dependency
  tree into its own `.build`. That is the gate's 65 minutes.
- The set H gate ran in a fresh scratch worktree with no builds.

Each piece: the change, where, and the check that proves it. Done one at a time, in a worktree cut from
exchange; nothing lands on exchange until Bob says so.

| # | Piece | Change | Check |
|---|---|---|---|
| 2.1 | Rust cache for every cargo run (DONE) | `~/.cargo/config.toml` points at the wrapper that drops CARGO_TARGET_DIR (this Mac only; the repo and Windows builds untouched) | Build one crate in two worktrees through plain make; the second shows nearly all Rust hits in `sccache --show-stats`. Evidence: SubstrateLib/rust by plain make, old setting 0 of 12 Rust hits (8 s), new setting 9 of 12 (4 s; the 3 were local crates not yet cached under the new key). Backup saved/cargo-config-before-2.1-2026-10-23.toml |
| 2.2 | Swift: build each module once per worktree (automatic). RESULT 2026-10-23: both routes fail; see 2.2 findings | Try first: `scripts/moot-test` gives every package one shared build folder per worktree (`swift test --scratch-path <worktree>/.build-swift`). If SwiftPM does not reuse modules across packages that way, try the second route, xcodebuild with one shared DerivedData, and keep whichever passes the check | Build CorpusKit, then PersistenceKit: PersistenceKit compiles only its own code. Both suites pass with the same test counts as today. Going back to CorpusKit rebuilds nothing |
| 2.3 | Warm start in every new worktree | `make warm` clones exchange's Swift build folder as well as cargo-target (APFS copy-on-write, near-instant, no extra disk) | A fresh worktree's first `make zone-test` compiles only its zone's own code (build log and time) |
| 2.4 | Warm gate | The integration test run starts from the integration checkout's builds, not a fresh worktree | Swift roots take about their test time plus their own compile, not 7-28 minutes each |
| 2.5 | DerivedData per worktree | The Mootx01-App and Mootx01-Setup xcodebuild recipes in the Makefile add `-derivedDataPath <worktree>/DerivedData` | Two worktrees build Mootx01-App at the same time; neither touches the other's output or ~/Library |
| 2.6 | The apps/mootx01 Swift test hang | Find why the process stays up after its tests finish (gate H log), and fix the cause | The suite exits within seconds of its last test |
| 2.7 | The new test shape, ready for zones | Write the shape down (Rust: one `tests/main.rs` that includes the other files as modules, `autotests = false`, unit tests in `#[cfg(test)]`; Swift: Swift Testing only) and add `make test-shape`, which lists every zone not in the shape | Today it lists AriaMcpKit (121 test programs), PersistenceKit (63), CorpusKit (57) and the rest, and the 12 XCTest files; GeniusLocusKit and LocusKit pass |
| 2.8 | Slow-test report | `make test-times DIR=<zone>`: every test over 5 seconds with its time. Swift prints per-test times already; Rust needs cargo-nextest (not installed) for the report | It names the known cases: CorpusKit's 39.7 s group, SynapseKit's 10,000-record test, minisign's 11.5 s waits |
| 2.9 | codeteam fixes before relaunch | The 70% prompt only in the session, never as an inbox message; a feature's branches deleted, here and on GitHub, when its work lands; `zone.mk` warms the new Swift folder | codeteam's test suite, plus a test for each |
| 2.10 | CE leak in the Makefile | Remove the `benchmark-ee` reference Backporter found | Backporter's leak check passes on the Makefile |

2.2 findings (worktree rebuild/cache-b; object files compiled per build, measured against the previous build's end):
- Route 1, one shared `--scratch-path` for all packages: SubstrateLib cold; PersistenceKit 1,069 (its own 227 + outside
  packages; SubstrateTypes reused); SubstrateLib 0 (3 s); PersistenceKit 0 but 67 s; SubstrateML 66 (own only);
  PersistenceKit 792 (swift-crypto, swift-nio-ssl rebuilt); SubstrateLib 41 (SubstrateTypes rebuilt). Switching root
  packages re-resolves the shared folder and brings rebuilds back, plus about a minute with nothing compiled.
- Route 2, xcodebuild with one shared DerivedData: SubstrateTypes recompiled on every switch (32 each time), swift-crypto
  again whenever PersistenceKit came back (540, 367).
- A package's .build copied to another worktree (APFS clone): 140 of 140 recompiled. SwiftPM ties a build to its folder's
  absolute path, so warming Swift by copying from exchange has never worked (make warm's Swift part is ineffective).
- What works: rebuilding a package in the same folder compiles only what changed (SubstrateLib again: 3 s, 0 compiled).
  The cost comes from builds that start in a new folder: every request lead's new worktree, and the gate's.

2.2 compilation cache (Xcode 27.2; route chosen by Bob 2026-10-23), worktrees rebuild/cache-b and cache-c, both cut from
exchange 401062d926, one machine-wide cache at ~/Library/Developer/moot-compilation-cache. xcodebuild build-for-testing with:
COMPILATION_CACHE_ENABLE_CACHING=YES, COMPILATION_CACHE_CAS_PATH=<the cache>, SWIFT_ENABLE_PREFIX_MAPPING=YES,
CLANG_ENABLE_PREFIX_MAPPING=YES, SWIFT_ENABLE_EXPLICIT_MODULES=YES, and three path mappings for Swift (-scanner-prefix-map) and
clang (-fdepscan-prefix-map): <top package>/.swiftpm/xcode=/^wd, <DerivedData>=/^dd, <worktree>=/^src. Shared
-clonedSourcePackagesDirPath. Xcode's own mapping covers only Xcode, SDK and toolchain paths; without the three, compile
commands differ by folder and miss.
- Same package, other worktree: PersistenceKit cold 136 s; in cache-c 30 s, 1,217 hits / 0 misses.
- Other zone's package, other worktree (after adding the /^wd mapping; the working folder was the only one of 108 arguments
  that differed): SubstrateLib 71 hits / 72 misses (before: 5 / 99), the misses being libraries PersistenceKit never
  compiled and SubstrateLib's own test bundles; SubstrateML then 73 / 19, misses only its own test bundle.
- Cache size after these runs: 2.5 GB. Needs a cap and age cleanup.

Rust audit (2026-10-23, PersistenceKit/rust through plain make, worktrees cut from exchange):
- cold (cache-b) 49 s, ~115 crates; sccache only (cache-c) 45 s, 107 hits but our own crates (incremental: not cacheable),
  proc-macros and build scripts (crate-type: not cacheable) compiled again; cache-b's cargo-target copied in (APFS clone)
  plus sccache (cache-d) 4 s, 5 crates (only workspace crates, whose path changed). A copied Rust build folder stays
  valid; a copied Swift one does not.
- So make warm's Rust part (clone exchange's cargo-target) is right; exchange's cargo-target must be kept built after each
  change to exchange. cargo-warehouse rejected (a shared target folder: cargo's lock and fingerprint clashes).
- Opportunities: one test program per kit (step 5) cuts link steps; nextest (2.8); later, maybe non-incremental library
  crates in the warm build so sccache shares them across zones.

Design agreed 2026-10-23 (Bob): every working worktree is cut from exchange; a zone's holding tree (also cut from exchange)
merges finished work, builds, tests, pushes up, and is removed. When a coordinator asks for a lead worktree, codeteam's
hook cuts it and runs a mechanical warm build of the zone's tests (Swift through the compile cache, Rust from a clone of
exchange's cargo-target plus sccache); the lead then rebuilds only what it changes. Exchange is built after every change
so both caches hold the newest exchange code. make clean removes a worktree's own output and never touches the shared
caches (which get a size cap and age cleanup). A worktree lives until its work is in exchange, then is removed.

2.2 switch (branch rebuild/build-system, worktree ~/devlop/team-moot/rebuild/build-system, commit e5549ca73a, pushed):
scripts/moot-test runs Swift tests through scripts/moot-test-xcode.py when MOOT_SWIFT_XCODE=1; exit 87 = no xcodebuild
form for the arguments, swift test runs as before; GitHub, Linux and CE never set the switch.
- Found while building it: (1) xcodebuild passes only TEST_RUNNER_* variables to tests, so the helper passes the whole
  environment that way (checked on a throwaway package). (2) Traits: --traits names become compilation conditions
  (checked for #if; GeniusLocusKit's counts still to compare). (3) The path mapping also rewrote #filePath in compiled
  tests to /^src/..., which broke the 206 test files that find fixtures beside their source; replay mapping does not
  undo it, and the test process starts in /private/tmp. Fix: mappings only for library code (OTHER_SWIFT_FLAGS =
  $(MOOT_SWIFT_MAP_$(MACH_O_TYPE)), unset for mh_bundle test bundles); libraries still come from the cache, each zone's
  own test code compiles once per worktree.
- Results: SubstrateLib 206/206 same as swift test, fresh worktree 143 hits / 0 misses (11 s); --filter gives the same
  3 tests (6 s against 15 s); PersistenceKit 999/999 in the same seven runs, all passing, live PostgreSQL tests ran.

Step 2 as built (2026-10-23, Bob: "build it now, we'll correct if the test fails"):
- Repo, branch rebuild/build-system (worktree ~/devlop/team-moot/rebuild/build-system, on GitHub): e5549ca73a moot-test
  xcodebuild switch; c612dd2522 traits beyond the default fall back to swift test, --build-only; c61c862e41 app
  DerivedData per worktree (2.5) and make test-shape (2.7); 9612bd56db make test-times (2.8, cargo-nextest 0.9.149
  installed by brew); then the Makefile CE-leak comment (2.10; check-shared-selfcontained passes).
- GeniusLocusKit traits: xcodebuild applies the default traits (every migration test target has the same count: 1,911
  of 1,918); only Developer's 7 tests (MOOTX01_DEVELOPER, the recall signal log) need it on. Until then GeniusLocusKit's
  zone tests fall back to swift test (safe, no cache for its own package).
- make warm (codeteam zone/zone.mk): copies cargo-target and graft, then compiles the zone's tests: Rust --no-run through
  sccache, Swift build-for-testing through the compile cache. Fresh worktree, PersistenceKit: Rust 5 crates, Swift
  1,115 cache hits / 94 misses (its own test code).
- codeteam: worktree-create.py runs make warm for zone lanes when MOOT_SWIFT_XCODE=1 (timeout 900 s set on the global
  WorktreeCreate hook in ~/.claude/settings.json, backup saved/claude-settings-before-worktree-timeout-2026-10-23.json);
  moot.toml [env] MOOT_SWIFT_XCODE=1 (every team-moot session, Nagatha's gate included: 2.4); the 70% prompt is no longer
  posted to the inbox; the zone guard allows test-shape, test-times, pg-up, pg-down; codeteam branch-audit lists
  branches outside Bob's rule here and on GitHub (moot.toml branch_allow = unit/*, rebuild/*); first run: clean, 47 = 47.
- make test-shape today: 27 Rust crates off (AriaMcpKit 121 programs, PersistenceKit 63, CorpusKit 59, GLK migrations 46,
  NeuronKit 39, ...); XCTest in ModelRuntimeKit 5, FactExtractionKit 1, seed-generator 6. GeniusLocusKit and LocusKit
  main crates in shape.
- make test-times, SynapseKit/rust: 381 tests in 27 s under nextest; 5 over 5 s (two 10k-record cap tests 26 s each,
  hnsw build tests 24.5 s and 15.3 s, a mih bulk build 7.4 s).
- GeniusLocusKit's Developer trait (Bob: falling back is not acceptable): the helper reads each requested trait's defines
  from the package's manifest (swift package dump-package) and applies them only to the targets it names
  (SWIFT_ACTIVE_COMPILATION_CONDITIONS=$(MOOT_TRAIT_DEFS_$(TARGET_NAME:c99extidentifier))); traits that link targets or pass
  traits on fail loudly (see below). GeniusLocusKit default+Developer lists 1,918 tests, the same 1,918 as swift test by target
  and name; Developer adds the recall-signal-log tests. Built in 81 s through the cache.
- No fallback (Bob: it must fail loudly; swift test would build into the tree with nothing to say so): with
  MOOT_SWIFT_XCODE=1 moot-test never runs swift test or swift build. No xcodebuild form -> FAILED, exit 2, naming the
  argument and MOOT_SWIFT_XCODE=0 as the deliberate way. ASan (-enableAddressSanitizer, own DerivedData), the GLK latency
  suites, the CVK perf benchmarks and build-one go through the helper; release builds refuse. Checked: an unsupported
  argument fails loudly, build-one and a normal run pass, the aria-mcp release build refuses; no .build created by any.
- 2.5 checked 10-23 23:28: build-system and warm-test ran `make build-apple-app-macos` at the same time, both exit 0
  in ~155 s, each app in its own `<worktree>/DerivedData/Mootx01-App-macOS`; ~/Library/Developer/Xcode/DerivedData
  unchanged (25 entries before and after, no Mootx01-App-macOS). Both logs carry xcodebuild's odd "failed with exit
  code 0 but produced no further output" line; the build still succeeds.
- Found on the way (pre-existing, not ours): the GitHub release `models-arctic-embed-s-w60` apple tarball (09-19) no
  longer matches `tools/encoder-models/encoder-models-apple.json` (changed 10-02, af0e6fba31), so a fresh worktree's
  app build fails in fetch-release (sha256 mismatch on ArcticEmbedS.aimodel). The 10-02 export is in
  ~/devlop/benchmark-work/models/apple/arctic-embed-s-w60 (verifies); cloned into both test worktrees for the check.
  Bob 10-23: no working model exists, the 10-02 one is busted, and the 10-02 loader refuses the older one; the
  app build's model step is off (5094776393 on rebuild/build-system; MOOT_APP_FETCH_ENCODER=1 turns it on). The app
  builds with an empty Resources/arctic-embed-s-w60 (warm-test: exit 0, bundle folder empty). The 10-02 copies were
  removed from both test worktrees. Not changed: release.yml still fetches the model for release builds.
- Not done (then): 2.6 the apps/mootx01 hang (gate H logs are gone; reproduce in
  step 3); the cache cap is settled (below).
- Cache cap (Bob: large enough for a full build, not aggressive; 80 GB acceptable): COMPILATION_CACHE_LIMIT_SIZE is
  validated (a bad value fails the build; 1G and byte counts accepted). Measured on a copy: past the limit, new output
  goes to a fresh generation, the old one stays readable (used entries copied forward) and is deleted when the new one
  reaches the limit, so the cache holds up to ~2x the limit. Set 40G (bae7f4f734): ~80 GB worst case; one generation
  holds several full Swift builds (4.3 GB after GLK, PersistenceKit and their libraries). Rust: SCCACHE_CACHE_SIZE=200G
  in moot.toml (cache 15 GB today), unchanged.

Step 2, finished 2026-10-23 night (Bob: "implement, don't stop"):
- Exchange warmed after every push-up (codeteam warm_exchange -> make warm-build in the exchange worktree, background,
  log <team>/warm-exchange.log); make warm = copy + warm-build (codeteam cbfc2db).
- Patrol reports branches outside the rule (branch_leftovers shared with branch-audit).
- Test flow in the agent catalog (b9067ef, installed: 10 agent files): pre-flight chooses and proves the test set,
  coders run it, post-flight (Adams, reviewer) runs the changed functions' tests, no zone-suite run in a request,
  levels above trust, Kong catches lies, Nagatha's integration run is the whole product. 5-second rule in
  zone-discipline.md.
- Worktree hook checked end to end (simulated WorktreeCreate input from a zone lane): cut + warm in 54 s.
- 2.6 apps/mootx01: no hang through the new runner. Its failures under xcodebuild were runtime differences, now
  matched to swift test: (a) the test process starts in /private/tmp, not the package folder: one test file used the
  short #file (Swift 6) and only worked from the package folder -> #filePath five levels up (HarnessMemoryTests);
  (b) xcodebuild sets OS_ACTIVITY_DT_MODE=YES, which mirrors system log lines into a test's own stderr; a
  TEST_RUNNER_ value (NO, empty) still leaves it set, and OS_ACTIVITY_MODE=disable broke a test that counts mootai
  children -> the helper writes the package's own scheme (MootTest-<Name>, git-ignored .swiftpm) that builds every
  target and runs tests with OS_ACTIVITY_DT_MODE unset. apps/mootx01: 1,747/1,747 in 99 s; SubstrateLib 206,
  PersistenceKit 999 still pass. -onlyUsePackageVersionsFromResolvedFile: xcodebuild never rewrites Package.resolved
  (a plain swift test run had moved one dependency 1.33.1 -> 1.33.2 in the work tree; restored).
- Commits on rebuild/build-system: d534786e90 (own scheme, the test fix), c3e6e51ad7 (resolved-file pin).

Step 3, CorpusKit (Bob's pick), on rebuild/build-system, all tests passing at every step:
- rust: 58 programs -> 2 (tests/main.rs, autotests off), 458 tests before and after, 52 s -> 34-39 s (three runs).
  Found: 14 file-private locks for process-wide state (Intellectus sink, env) had to become one shared lock
  (tests/serial) once the files share a process; one test failed until then. (69c3a76185)
- rust-providers: 22 programs -> 2; files with their own [[test]] keep its required-features as #[cfg] on their mod
  line; sibling helper files (scratch, basis_fixture) declared once; the same 186 distinct tests (helper tests ran once
  per including program before: 201 runs -> 193); 37 s -> 9 s. (c510611bdb)
- Swift: GlobalTestLock (one exclusive async lock taken by 132 call sites) gets a shared mode; only the three files
  that touch Intellectus keep it exclusive; shared holders never wait behind a waiting exclusive one (FIFO made a convoy
  behind a 70 s test). reportsOncePerBatch: 501 docs/batch 500 -> 6 docs/batch 5, 74.5 s -> 0.2 s. Main target 86.6 s
  -> 32.3 s; 614 tests pass; over 5 s 56 -> 23, the rest mostly queue time of the six exclusive telemetry tests and
  CPU contention (b1: 26-32 s in the full run, 3.4 s alone). (5ce77e031a)
- Lessons for the mission: merged programs expose shared global state (one shared lock); compare test NAMES, not only
  counts; whole-target exclusive locks serialize everything (shared/exclusive); shrink setups to the smallest size
  that proves the point; judge slowness alone, not in the parallel run; keep feature gates exactly.
- Baseline flake noted: crash_recovery_reclaim_tests killed_peers_claim_is_reclaimed... failed once under load.

Order: 2.1 (small, proves the cache), 2.2 (the big one, decides 2.3 and 2.4), 2.3, 2.4, 2.5, 2.6, 2.7, 2.8,
2.9, 2.10. 2.2 is the only one that can fail as designed; if both routes fail, it comes back to Bob before
anything else is built on it.

## Checklist: nothing forgotten

From the 10-22 design doc (# = its problem number) and today's findings. Each item names the
step that covers it. State on 2026-10-23 is from a read-only check of exchange 401062d926.

| Item | Covered by | State |
|---|---|---|
| #1 External Rust crates once per machine (sccache) | 2 | Done: ~/.cargo/config.toml uses the wrapper for every cargo run on this Mac (2.1) |
| #1b The cache in the repo itself, not only codeteam's env (Windows builds must keep working) | 2 | Not done on purpose: 2.1 covers this Mac; putting it in the repo would change GitHub and Windows builds |
| #2 One Rust test program per kit | 3, 5 | GeniusLocusKit, LocusKit, CorpusKit done. The rest is step 5 (make test-shape lists them) |
| #2b Unit tests in #[cfg(test)] beside the code | 3, 5 | Not checked per zone yet |
| #3 Incremental on for dev and test | done | Off only under CI |
| #4 Age sweep, never wipe the target dir | done | cargo-sweep.sh, 40 GB ceiling, ages 7 3 1 days |
| #5 Swift deps and shared libs stop rebuilding in every package (the gate's ~65 min) | 2 | Built: xcodebuild + compilation cache (MOOT_SWIFT_XCODE=1) |
| #6 Own target dir per worktree, shared cache, no shared lock | done | |
| #7 Disk: one copy of each dependency | 2, then measured | Not fixed: 79% used, 398 GB free |
| #8 DerivedData per worktree for Mootx01-App and Mootx01-Setup | 2 | Done; Mootx01-App checked with two worktrees 10-23 |
| #9 Swift Testing in non-GUI packages: ModelRuntimeKit 5 XCTest files, FactExtractionKit 1, tools/seed-generator 6 | 5 | Not started |
| #10 Agents stay within scoped builds | done | Zone guard (codeteam 6556796); the new helpers too: moot-test-xcode.py and test-times.py on another zone are refused (found checking the mission's commands, 10-23) |
| Gate warm start: the gate runs from existing builds, not a fresh worktree | 2 | Built: Nagatha's runs use the shared compile cache (MOOT_SWIFT_XCODE=1); exchange warmed after each push-up |
| apps/mootx01 Swift test hang: tests done in 9 s, process idles to the 900 s kill | 2 | Done: no hang through the new runner, 1,747/1,747 in 99 s |
| Slow-test report: lists every test over the limit with its time (Swift prints times; Rust needs cargo-nextest, not installed) | 2 | Built: make test-times (cargo-nextest installed) |
| Per-test time limit as a standing rule | 4 | Decided 5 s; in zone-discipline.md |
| Hunt in every zone: shared waits (CorpusKit 39.7 s / 80.4 s / 18.5 s groups), oversized setups (SynapseKit 10,000 records, LocusKit 2,000 items), real timeouts (minisign 11.5 s), tests over a minute (about 20 Rust, e.g. percentiles_use_nearest_rank_not_interpolation) | 4, 5 | Not started |
| Test flow (Bob 2026-10-23): pre-flight picks and proves the tests; coder uses them; post-flight runs only the changed functions' tests; levels above trust; Kong catches lies. No full-suite re-runs per step | 4 | Done: agent catalog b9067ef, installed |
| Test records keyed to content, not commit | done | codeteam a34a07e |
| Branch rule (Bob): GitHub mirrors the machine; idle = only stable/1.0.x, develop/1.1.x, exchange, integration, lane/*, (pins) plus work in progress. One-time cleanup handed to Backporter: scratchpad/rebuild/branch-cleanup/BRANCH-CLEANUP-2026-10-23.md | Backporter | Done by Backporter 2026-10-23: 46 branches on both sides at the same commits; 461 local + 24 GitHub deleted; bundle saved/branches-before-cleanup-2026-10-23.bundle verifies (398 branches; all 21 uncommitted-work snapshots checked inside it); names and commits in saved/refs-before-branch-cleanup-2026-10-23.txt. gc.auto still 0 |
| codeteam deletes a feature's branches (here and on GitHub) when its work lands, and request leads' worktree-agent-* branches when their work is squashed | before 5 | Done: codeteam af17eb6, hourly sweep deletes landed worktree-* and unit/* here and on GitHub; unlanded work and other kinds stay (patrol reports them). 143/143 codeteam tests; real repo dry run: 0 to delete |
| The 70% prompt is not sent as an inbox message (it woke sleeping lanes) | before 5 | Done (zone-guard: session only) |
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

1. (approved 10-24) 2. (landed 10-24 on Bob's go; Kong did not review it) 3. Rust sccache cap: 200 GB as now, or lower.



## Zone migration (step 5)

One line per zone, filled in when the mission goes out.

| Zone | Rust test programs before / after | XCTest files | Slow tests before / after | Status | Evidence |
|---|---|---|---|---|---|
