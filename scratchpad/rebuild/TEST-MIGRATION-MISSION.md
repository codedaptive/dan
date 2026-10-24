# Mission: migrate every zone's tests to the new shape, and make them fast

From Bob, for Orc-Moot to give each zone lane as one request (`test-migration`). Written
2026-10-23 from the CorpusKit proof (BUILD-REBUILD step 3). **Approved by Bob 2026-10-24.**

## State at launch (2026-10-24)

- Exchange is at 5094776393: the new build system, the CorpusKit proof and the app build without
  the encoder model (no working model exists; `make build-apple-app-macos` skips that step and
  says so, the app carries no bundled encoder).
- Every `lane/<lane>` branch was reset to exchange, here and on GitHub, and every zone's
  standing worktree was cut fresh from it. Work that had not landed before the halt (ten lanes:
  AriaLexiconLib, AriaMcpKit, EstateEncryption, GeniusLocusKit, NeuronKit, PersistenceKit,
  SubstrateLib, SynapseKit, VaultKit, mootx01) is saved, not lost:
  `~/devlop/codeteam/saved/lanes-before-reset-2026-10-24.bundle` and the 10-23 snapshots. Not during
  the migration: AFTER a zone's test migration has landed, that zone reviews its saved work
  (per lane: old tip and every file, in `~/devlop/codeteam/saved/lanes-before-reset-2026-10-24-UNLANDED.md`)
  and confers with Orc-Moot whether to recover it or simply redo what it did to get its prior
  mission done (Bob, 2026-10-24). Recovered work comes in on a feature, through the usual flow.
- This request comes before any open item a lane's notes carry from before the halt.
- A fresh standing worktree has no build yet: run `make warm` first (it copies the Rust build
  and compiles the zone's tests from the shared caches).

## Why

The tests were slow for reasons nobody chose: one compiled program per test file (AriaMcpKit
had 121), one lock that made a whole Swift target run one test at a time, setups hundreds of
times bigger than the point they prove, and the same suites re-run at every step. A full moot
test run took about four hours; the target is about twenty minutes. Each zone knows its own
tests best, so each zone migrates its own, in its own zone only.

**Migrate, do not reinvent.** Every test keeps its assertions and what it proves. The shape
and the cost change; the meaning does not. A test that cannot keep its meaning in the new
shape is reported to Orc-Moot, not rewritten.

## Before you start (already true when this mission goes out)

- The build system is in exchange: Swift tests run through xcodebuild with the shared compile
  cache (`MOOT_SWIFT_XCODE=1`; nothing runs `swift test`, and anything without an xcodebuild
  form fails loudly), Rust through sccache, new worktrees arrive built (`make warm`).
- `make test-shape` lists every crate and package not yet in the shape.
- `make test-times DIR=<package or crate>` lists every test over 5 seconds, slowest first.
- Bob's test flow and the 5-second rule are in `.claude/rules/zone-discipline.md`.

## What each zone does

### 1. Baseline (before any change)

For each of your crates and packages, record and keep in your request report:
- Every test by name and its result: Rust `make zone-test-one DIR=<zone>/<crate> CARGO_TEST_ARGS="--no-fail-fast"`
  (and `-- --list`), Swift `python3 scripts/moot-test-xcode.py <package> --list` plus one full run.
- `make test-times DIR=<package or crate>`.
A test that already fails in the baseline is listed as such; it is not yours to hide.

### 2. The shape (zones listed in the table)

**Rust: one integration-test program per crate.** GeniusLocusKit and CorpusKit are the examples
(`packages/kits/CorpusKit/rust/tests/main.rs`, `.../rust-providers/tests/main.rs`).
- `autotests = false` in `[package]`; one `[[test]] name = "main" path = "tests/main.rs"`.
- `tests/main.rs` lists every test file as `mod <file>;`. Shared helpers (a `tests/<name>/mod.rs`
  folder or a plain helper file) are declared there once; in each test file, `mod <helper>;`
  becomes `use crate::<helper>;`.
- A file that had its own `[[test]]` with `required-features` keeps exactly those features as
  `#[cfg(feature = "...")]` (or `#[cfg(all(...))]`) on its `mod` line.
- **The files now share one process.** Any test that changes process-wide state (a global sink
  or flag, environment variables, the working folder, a singleton) must hold one shared lock
  module (CorpusKit: `tests/serial/mod.rs`). Private per-file locks no longer protect anything:
  in CorpusKit, 14 of them had to become one, and one test failed until they did.
- Unit tests that live beside the code in `#[cfg(test)]` modules stay where they are.

**Swift: Swift Testing only.** XCTest stays only in the two GUI apps. Convert the XCTest files
listed for your package to Swift Testing, test for test.

### 3. The hunt (every zone with tests)

Every test over 5 seconds **when run alone** (`--filter` it; in the parallel run, CPU contention
and lock waits inflate times: CorpusKit's b1 showed 26-32 s in the full run and 3.4 s alone)
gets fixed or gets a stated reason as a comment at the test (`// slow: <reason>`). What the
CorpusKit proof found, and the fix for each:
- **A wait shared by many tests**: a lock taken by the whole target serializes it, and every
  test's time includes its wait (CorpusKit: trivial tests at 39.7 s). Take the lock only where
  the state is touched, and give it a shared mode for tests that only need others not to change
  the state under them (CorpusKit `GlobalTestLock.withSharedLock`).
- **An oversized setup**: use the smallest size that still proves the point (CorpusKit: 501
  documents in batches of 500 became 6 in batches of 5, 74.5 s -> 0.2 s, same assertions).
- **A real timeout waited out**: give the test a short one through the seam the code already has.
- **A sleep**: wait on the event instead.
- **A test that depends on where it runs**: a fixture found from the working folder or a short
  `#file` (Swift 6) breaks under xcodebuild, which starts tests in /private/tmp. Use `#filePath`.

### 4. Prove it and push

- The same tests by **name** pass after as before (compare the lists, not only counts: CorpusKit's
  helper tests had run once per including program, so the count fell while no test was lost).
- `make test-shape` no longer lists your crates and packages; `make test-times` shows every test
  under 5 s or with its reason.
- One feature, `test-migration-<zone>`, through the usual flow: post-flight runs the changed
  tests, Kong reviews.

### 5. CE leaks (three zones)

Backporter found references that must not reach CE; remove or rephrase them in the same request.

## Each zone's list

| Zone | Shape work | CE leak |
|---|---|---|
| aria-mcp-server | in shape | - |
| AriaLexiconLib | in shape | - |
| AriaMcpKit | `packages/kits/AriaMcpKit/rust`: 121 programs (121 files in tests/, autotests on) | - |
| CognitionKit | `packages/kits/CognitionKit/rust`: 14 programs (11 files in tests/, autotests on) | - |
| ContextDistillLib | `packages/libs/ContextDistillLib/rust`: 14 programs (14 files in tests/, autotests on) | - |
| ConvergenceKit | `packages/kits/ConvergenceKit/rust`: 14 programs (14 files in tests/, autotests on) | - |
| CorpusKit | in shape | - |
| EideticLib | `packages/libs/EideticLib/rust`: 4 programs (4 files in tests/, autotests on) | - |
| EngramLib | in shape | - |
| EstateEncryption | `packages/libs/EstateEncryption/rust`: 4 programs (4 files in tests/, autotests on) | `/Users/someone/` in Tests/EstateEncryptionTests/InstallKeyCustodyTests.swift |
| FactExtractionKit | `packages/kits/FactExtractionKit/rust-providers`: 18 programs (18 files in tests/, autotests on); `packages/kits/FactExtractionKit/rust`: 9 programs (9 files in tests/, autotests on); `packages/kits/FactExtractionKit`: 1 XCTest file(s) | `kgf-model-lab` paths in Sources (FactTemplateLibrary, BonsaiJudgeText, CoreAIArcticSelector, JevFactJudge, ModelPackageReceipt) and the kgf acceptance tests |
| GeniusLocusKit | `packages/kits/GeniusLocusKit/rust-migrations`: 46 programs (27 files in tests/, autotests on) | - |
| IntellectusLib | in shape | - |
| LatticeLib | `packages/libs/LatticeLib/rust`: 18 programs (18 files in tests/, autotests on) | - |
| LocusKit | in shape | - |
| LoopbackHTTP | in shape | - |
| ModelRuntimeKit | `packages/kits/ModelRuntimeKit/rust`: 2 programs (2 files in tests/, autotests on); `packages/kits/ModelRuntimeKit`: 5 XCTest file(s) | - |
| moot-agent-skills | in shape | - |
| moot-bridge | `apps/moot-bridge/rust`: 5 programs (5 files in tests/, autotests on) | - |
| moot-math-speedtest | in shape | - |
| moot-memory-adapter | in shape | - |
| moot-mgr | `apps/moot-mgr/rust`: 8 programs (8 files in tests/, autotests on) | - |
| MootFoundationModelsKit | in shape | - |
| MootIntentKit | in shape | - |
| MootProductIdentity | `packages/libs/MootProductIdentity/rust`: 4 programs (4 files in tests/, autotests on) | `workcrews/` in MootProductIdentityTests.swift and rust/tests/root_literal_scan.rs; `/Users/someone/` in MootProductIdentityTests.swift |
| mootx01 | `apps/mootx01/rust`: 18 programs (18 files in tests/, autotests on) | - |
| Mootx01-App | in shape | - |
| Mootx01-Setup | in shape | - |
| NeuronKit | `packages/kits/NeuronKit/rust`: 39 programs (39 files in tests/, autotests on) | - |
| ObserverSink | `packages/libs/ObserverSink/rust`: 2 programs (2 files in tests/, autotests on) | - |
| OnnxRuntimeLib | `packages/libs/OnnxRuntimeLib/rust`: 2 programs (2 files in tests/, autotests on) | - |
| PersistenceKit | `packages/kits/PersistenceKit/rust`: 63 programs (63 files in tests/, autotests on) | - |
| QueueKit | `packages/kits/QueueKit/rust`: 24 programs (18 files in tests/, autotests on) | - |
| SubstrateKernel | `packages/libs/SubstrateKernel/rust`: 5 programs (5 files in tests/, autotests on) | - |
| SubstrateLib | `packages/libs/SubstrateLib/rust`: 6 programs (6 files in tests/, autotests on) | - |
| SubstrateML | `packages/libs/SubstrateML/rust`: 14 programs (14 files in tests/, autotests on) | - |
| SubstrateTypes | in shape | - |
| SynapseKit | `packages/kits/SynapseKit/rust`: 23 programs (23 files in tests/, autotests on) | - |
| tooling | `tools/seed-generator`: 6 XCTest file(s) | - |
| VaultKit | `packages/kits/VaultKit/rust`: 23 programs (23 files in tests/, autotests on) | - |

Every zone, listed or not, does steps 1, 3 and 4. tools/seed-generator's XCTest belongs to the
tooling lane. apps/mootx01's one cwd-dependent test (HarnessMemoryTests) is already fixed.

## Done

All zones done: `make test-shape` prints "every crate and package is in shape"; no test over
5 s without a stated reason; Nagatha's integration run of the whole product passes and is timed
against the gate H four hours.
