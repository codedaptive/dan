# SPEC: branch flow v5.1, as built (2026-11-08, through D308 on 2026-11-10)

**Superseded in part, 2026-11-10.** Its landing, testing and review sections are replaced by
`SPEC-branch-flow-v5.2.md`, which is built (decisions 314 to 327) and live on main. Those are §4 the check before a
merge, §8 the full test run, and the review rules (v5.2, line 4), together with what v5.2's "Removed from v5.1" table
lists. Worktree cutting, warm clones and disk cleanup still stand as in §2. This file stays as the record of v5.1 as
built. Where it and v5.2 differ, v5.2 describes the code. Every time limit this file sets on a local command or a
test run (`step_timeout_s`, `tests_timeout_s`, `interface_timeout_s`) is removed by `SPEC-time-limits-2026-11-28.md`.

What `codeteam-land` does today, on the eight teams. It replaces one of v5's rules, by Bob's decision: a work order waits for Kong's verdict only when it is one of
the blocking kinds in §4 (review after landing, D272). Otherwise it replaces nothing in v5's rules. It writes down everything
built after the 11-06 spec (`SPEC-branch-flow-v5.md`, amendments A1-A6), which so far lived only in DECISIONS
216-304, the code and its tests. Where this text and the 11-06 spec differ, this text describes the code.

Two rules, unchanged.
**A zone never receives work that has not landed.** The only way work reaches another zone is through integration.
**Nothing counts as tested unless the landing tool tested it.** A lead's own test runs are for the lead.

Program: `bin/codeteam-land <manifest> <command>`. Tests, at their paths in this fork: `tests/integration/land-alpha.py`, `land-lab.py`,
`land-fixes.py`, `land-fixes-b.py`, `land-fixes-c.py`, `land-contracts.py`, `land-unblock.py`, `land-reach-direct.py`; `tests/validation/land-alpha.py`, `land-migrate.py`, `land-lab.py`, `land-docs.py`, `land-fixes.py`, `review-after-landing.py`; `tests/unit/land-env.py`, `land-fixes-d.py`; `tests/zone-tool-guards.sh`, `zone/tests/zone-test-group.sh`. `land-base-red.py` and `land-unfinished.py` were removed with the code they tested (D315). Operational record: `docs/design/v5-team-moves.md`.

## 1. Team kinds

| Kind | Manifest | Integration | Base |
|---|---|---|---|
| factory | default | `integration` (or `[land] integration`) | `base` (main, develop, develop/1.1.x); moves only by `promote` |
| lab | `mode = "lab"` | the base branch itself | the same; a landing fast-forwards the base checkout in place |

A lab landing keeps the orchestrator's uncommitted edits in other files of the base checkout (D225).

State on 2026-11-08: aimodel and bench (lab); codeteam, forge, moot, tessera and codegraph (factory) on v5. codegraph
was adopted with ten load-sensitive upstream test files named as known-failing, so it is not green yet (D244).
fulcrum is not moved (Bob: later).

## 2. Trees and folders

```
<repo>                       base checkout: the orchestrator's and designer's; never a lead's tree
<root>/wo/<zone>/<wo>        a work order tree, branch wo/<zone>/<wo>, cut from integration's tip
<root>/land/landing-tree     one per repo; checked out to integration's tip for each batch, under the lock
<root>/land/validate         the full-suite clone (local tier); alphallm has its own for moot
<root>/workcrews/<lane>      a coordinator's zone folder: ledger and notes, no code, not a checkout
<root>/exchange/Kong         Kong's session folder;   <root>/integration/Nagatha  Nagatha's (no checkouts)
```

- No exchange, no standing lane worktrees (`codeteam-check-team` checks both).
- `wo-cut` adds the worktree, clones the warm cache from the landing tree with `cp -c` (`cargo-target`, `target`,
  `.build`, `node_modules`), runs `[land] prepare` when its key file changed (codegraph: `npm ci`, keyed on
  `package-lock.json`), makes the manifest's `[root_links]` beside it, and seeds its CodeGraph index (D219, D227, D229).
- Swift builds are not copied (SwiftPM ties a build to its folder): they warm through Xcode's compile cache
  (`MOOT_SWIFT_XCODE=1`, `bin/swift-test-xcode`). forge: cut 2 s, warm 22 s (D243).
- The WorktreeCreate hook cuts a lead's tree with `wo-cut` before any git check. A staff session's tree
  (`--staff-as-orc`) gets the orchestrator's walls (D221).
- A work order tree with no commit and no edit for `idle_hours` (6) gets `make zone-clean` once (D220). The newest
  edit comes from `git status` (ignored files do not count), not from a walk of the tree (D246).
- Below 150 GB of free disk (`CODETEAM_DISK_MIN_GB`; free space is what `share/codeteam_disk_free.py` returns, the
  volume's available capacity for important usage, purgeable space included, never statvfs, df or du: Bob,
  2026-11-23, creator #14918), the watchdog (§9) also removes the build output (`target`,
  `cargo-target`, `.build`, `DerivedData`, never a symlink) from each work order tree that has no queued or running
  build-queue job and has been idle for 30 minutes, oldest tree first. Idle is measured from the newest of: the last
  commit, the git index, the files `git status` shows (as D246), and the build folders and their top entries. A held
  warm lock counts as busy. Trees under `wo/` with no work order record (a cancelled start) are swept too. The folders
  move into the team's `.trash`, which is emptied in the background. The tree and its branch stay, and its next build
  starts cold (D267).

## 3. Life of a work order

| # | Step | Who |
|---|---|---|
| 1 | `wo-cut <zone> <wo>`: the tree from integration's tip; a record in `land/wo/<wo>.json` | lead (through the hook) |
| 2 | The work. The lead tests as it likes; those runs are not evidence | lead, coders |
| 3 | `wo-pull <wo>` when the zone wants integration's newer landings: a merge, never a rebase | coordinator |
| 4 | `land <wo> [--with <wo2>...]`: integration merged in first (a conflict returns at once); the walls checked (a file outside the work order's own zone refuses with the list, whatever other zones also cover it, D253; such a file goes to its zone as a work order of its own, paired with `--with`); the reach recorded; the API delta and interface notice (§6); the work order is marked blocking or not (§4, Review). A blocking one sends Kong one review request, and a security path sends Perkins one too where the team has Perkins; `land` prints why it waits. `--feature <name>` tags its feature, and `--fixes <id>` names the findings it fixes | coordinator, tool |
| 5 | `verdict <wo> land|back --reason`, for a blocking work order only | Kong (and Perkins, `CODETEAM_SESSION=Perkins`) |
| 6 | Its turn in the queue: the batch is stacked in the landing tree, one squash per work order, in queue order | tool |
| 7 | The gate (§4), once on the batch | tool |
| 8 | Pass: each squash goes onto integration with `Landed-By: codeteam land-one`, `refs/landed/<wo>`, a row in `landed.log`. For a blocking work order, Kong re-reviews only when integration moved on its files since the review, not counting the append-only logs in `UNION_LOGS` (D263; D302 withdrawn by D308) | tool |
| 9 | The level each governed document the work order changed is owed is recorded (§7; nothing is written to the repo); the full suite on the new tip (§8); each reached zone that has a work order open is told, and no other (D253); the findings it fixes are closed; it joins its feature, and a feature now complete is sent for review after landing (§4) | tool |

Exit codes: 2 conflict, 3 gate failed, 4 bounced back by Kong, 5 refused (walls, missing review, guard).

## 4. The gate

Runs in the landing tree on the merged batch. The environment is the team's (`team_env`): its `[env]` (`{root}` and
`{home}` expanded as v1 expands them, to the team root and `<root>/team`, D262), codeteam's `zone.mk`,
`CODETEAM_LANDING=1` (zone-tool's guards stand aside), `ZONE_CHECK=0`, `ZONE_JOB_WAIT=0` (make puts no limit
of its own on the wait for a queued test; the gate's limits are below), `GROUP=unit` (the unit group only, D288), and
`TMPDIR=<root>/land/tmp/` like an agent's scratchpad (D239).

| Step | What |
|---|---|
| numbered entries | removed 2026-11-24 with the ceremony cuts: the gate no longer checks entry numbers |
| type check | `[land] check` (`""` turns it off), else the repo's `make check`, else `cargo check --workspace --all-targets`, `swift build --build-tests` or `bin/py-syntax-check`, by what the repo is |
| reached zones' tests | every zone whose reach contains a changed file, and every consumer of a changed contract file (§5), each by `zone_tests` below, through the build queue's `land` class (first, guaranteed share 2); the unit group only (Three kinds of test, below; D288) |
| repo gates | `[land] gates`, else `make check-gates BASE=<integration>` when the repo has it; `""` turns them off (codeteam, whose repo gate only repeated the zone tests, D249). moot's is `scripts/push-checks.py --checks bcd` (Bob, D254): checks b, c and d; a, e and h are the document stamp (§7) and the API delta (D231); f and g stay off |
| docs only | a batch whose files all end in `docs_only_suffixes` (`.md`) runs no build and no tests |

`zone_tests(zone)` (D238):
- a lane with its own `test` runs that, once;
- else `[land] test` (default `make --no-print-directory zone-test-one DIR={dir} CLASS={cls}`) per folder: every folder
  of a path lane (its `path` plus its `owns`, D243); for an `owns`-only lane (`path = "."`), only owned folders that
  are test roots (a package manifest, or a `tests`, `Tests` or `__tests__` folder);
- a folder that matches a glob in `[land] skip_tests` is no step: it holds integration or validation tests (tessera:
  `crates/*/tests` and `crates/*/tests/*`; D288);
- `{dir}`, `{zone}`, `{cls}` are filled by plain replacement, so shell braces in a template survive;
- a zone with no test folder runs nothing; so does a lane with `path = "."` and no `owns` (the whole repo), whose
  gate is then the type check and the repo gates (D246).

**No longer in force: `SPEC-time-limits-2026-11-28.md` removes the limits in this paragraph.**
The type check and each repo gate are bounded by `[land] step_timeout_s` (7200); a step past it is killed and fails
the gate (D247). The zones' tests share `[land] tests_timeout_s` (900, all zones together). A zone's test run that a
time limit ends (that limit, zone-tool's TIMEOUT or its idle watch) with no failing test recorded is UNFINISHED, not
FAIL: the landing goes on without it, its tree's leftover build-queue jobs are cancelled, and the orchestrator is told
once a day per set of zones to move those tests to the integration or validation group. A test that gave a wrong
answer still fails (D285).

A step that exits non-zero still passes when its output names zone-test records and all of them passed: PASS in the
output and in each record file, with only blank lines after the last record. A step killed at a time limit never
passes this way. This is the fix for codegraph's gate, which at load ~100 marked zones FAIL whose test runs had each
ended PASS with a record (D253, D255).

Never in the gate: the full suite (Bob, 2026-11-07: a full build is too slow for the gate), a lead's records,
`--untested`. A4's record closure is not built: no record answers in the gate.

Outside the gate, zone-tool's FAIL hold works like this: after a whole-zone FAIL, a whole rerun waits for a passing
run of the failing tests. Since the failure, any one of three passes clears the hold (R-20 as clarified by S-38; D247,
D253):
- a filtered run of the same DIR;
- a narrower DIR that the failing run's last lines name as a whole path token (a test file, for a Makefile that refuses
  filters);
- an unfiltered run of a wider DIR.

A DIR that is one test file is not a whole run. Work order trees (`/wo/`) share request trees' cap on whole runs per
DIR (`ZONE_WHOLE_BUDGET`, 4, plus grants).

### Review: before or after landing (D272)

Bob approved review after landing, with five conditions (D272; interface: `docs/design/review-after-landing.md`).
- **Blocking.** A work order lands on the gate alone unless it is blocking: it changes a file that is not a document,
  and either the interface or API check could not run (no CodeGraph index, a timeout, no answer), or it has an
  interface change (§5), public API removed or changed (§6), a contract file (§5), a security path or a data format
  or migration path. A blocking one needs Kong's `land`, and for a security path Perkins's too
  (`reviews/<wo>.<who>.json`). A documents-only work order never blocks.
- Path matches are case-insensitive globs on the changed files that are not documents. Security: `*crypt*`,
  `*keychain*`, `*/auth/*`, `*secret*`, `*sandbox*`, `*permission*`, `*credential*`, `*entitlements*`,
  `*/security/*`, `*codesign*`. Formats: `*migration*`, `*migrate*`, `*schema*`, `*.sql`, `*.proto`, `*/wire/*`,
  `*fileformat*`, `*/formats/*`. A team adds its own in `[land.review_after] security` / `formats`.
- Forward only: a work order queued before this went live has no `review` field and still needs Kong's verdict.
- **Features.** A work order's feature is its tag (`wo-tag <wo> --feature <name>`, or `land --feature`); an untagged
  one is a feature of one, reviewed as soon as it lands. A tagged feature is reviewed when none of its work orders is
  open and either `feature-done <name>` was said or its last landing is `feature_wait_hours` (4) old; the runner checks
  every minute. A work order landing after its feature's review starts the next round. Docs and revert work orders
  join no feature.
- **Owners.** Kong always; Perkins and Nagatha where the team has them (`[land.review_after] owners`). Each gets one
  REQUEST per set of features started together, naming each feature, round, work order (zone, hash, reviewed before
  landing or landed on the gate) and its findings file. Nagatha's adds `layers --feature` and `results.jsonl`; Kong's
  asks for the changelog lines. A round whose work orders Kong all cleared before landing is marked reviewed by Kong
  and not sent to Kong.
- **Findings.** `land/findings/<feature>.json`, written only through the commands (§9). Every finding names landed work
  orders of its feature (`--wo`, required). Each new one sends the orchestrator a `FIX-FORWARD <id> | zone ...`
  REQUEST; it goes to `Coord-<zone>` as a work order, never to a lead, and lands with `land <wo> --fixes <id>`, which
  closes the finding. One that is not real the orchestrator drops (`finding-drop <id> --reason`).
- **Layers.** `[layers] order`, lowest first (moot: `packages/libs`, `packages/kits`, `packages/apple`, `apps`).
  `layers` lists each path dependency (Package.swift `.package(path:)`, Cargo `path =`) that points to a higher layer,
  exit 1 when there is one; `--feature` lists only those the feature's round introduced. Nagatha files each as a
  `layer` finding.
- **Landed first time.** `first-time` reports, per landed work order (not `docs-` or `revert-`), whether it landed
  with no gate failure and no review sent back, then had no finding (not dropped) and no revert within
  `first_time_days` (7); `pending` until then. `landed.log` rows carry `feature`, `blocking`, `fixes`, and `review`
  `after` for one landed on the gate.

### Three kinds of test (Bob, D281; the landing check's part is built, D288 and D299)

Brief: `docs/design/brief-three-kinds-of-test-2026-11-09.md`. Built: the group parameter, the landing check's
unit-only run and the records per group. Not built: anything that runs the other two groups (below).
- **Unit:** checks one small piece of code in isolation and gives the same answer every run. It makes no network
  call, uses no real database or live service, depends on no other test, no timing, no sleep and no machine load, and
  runs in milliseconds. Coders write them. **Integration:** several units or a real dependency working together;
  Nagatha writes them. **Validation:** performance or accuracy; the repo orchestrator writes them. A test proves an
  outcome and never measures speed. A test that cannot pass on a busy machine is in the wrong group.
- Every test package has three groups, `unit`, `integration` and `validation`. The test command takes the group as a
  parameter, `unit` by default. There are two spellings, kept apart on purpose (D299):
  - `GROUP=<group>` for a repo whose own Makefile has `test-one`, which reads it;
  - `CODETEAM_TEST_GROUP=<group>` for a repo that uses zone.mk's `test-one` (codeteam), which does not hand `GROUP`
    to tests. `zone-tool test-one` passes it through to the tests while it still drops every other `CODETEAM_*` and
    `HERDR_*` setting: it names a group of tests, not a team, so it cannot point a test at a live team. Unset or
    `unit` is the unit group.
- **The landing check runs the unit group only** (D288): `GROUP=unit` is in the gate's environment, and the gate
  never sets `CODETEAM_TEST_GROUP`. `[land] skip_tests` takes whole folders of integration or validation tests out
  of the landing steps. A coder's own runs are unit runs too. Nothing in the other two groups holds up a landing.
- **Records per group.** A group other than unit is part of the `zone-test-one` record's key (` group=<group>` for
  `GROUP`, ` test-group=<group>` for `CODETEAM_TEST_GROUP`), so a unit record never answers for another group's run.
  A unit run's key is as it was, so no existing record is lost. zone-tool's whole-run retry guard (the FAIL hold,
  above) counts a later pass only from the same groups (D288, D299).
- **Not built: the runs of the integration and validation groups.** Bob settled both each night and before a
  promotion, on the quiet machine (AlphaMini) once he says it is ready. No codeteam program starts either group
  today; they run when someone runs them by hand (`GROUP=integration make zone-test-one DIR=<path>`, or
  `CODETEAM_TEST_GROUP=integration` in codeteam). The local full suite does not run them either: it is the same
  check as the gate, in the same environment (§8).
- A failing integration or validation run is fixed forward, as a failing full run is (§8, D280): a work order to the
  zone that owns it, and nothing that landed is undone.
- A test in the wrong group is moved when it is seen, as a small patch with the work that found it. The move is not
  a failure and blocks nothing.
- Still to be taken out: moot's 6-hour `step_timeout_s` (D269; still in `teams/moot.toml`, and since D285 it bounds
  only the type check and the repo gates), codegraph's known-failing test list, and the `slow:` comment as a way to
  keep a slow test in the unit run. The timed check at landing (work order slow-tests) is withdrawn.

## 5. Reach, walls and interface

- **Zones** come from the manifest's lanes: a path lane is its `path` plus its `owns`; a lane with `path = "."` is its
  `owns`. A lane's reference docs are inside its walls: its own `<ZONE>_SPEC.md` and `<ZONE>_INTERFACE.md`, and every
  reference doc the zone guard gives it (`lane_walls` `owns_doc`, `docs/_public` twins included), so landing and the
  guard give a doc to the same zone (D231, D246).
- **Reach (phase 1):** the zones that hold a changed file, plus every zone whose package depends on one of them
  directly by path (Cargo `path =`, `[patch]`, Package.swift `path:`), plus `scripts/`. Dependencies are not followed
  further: change X, and B which calls X is tested, but not A which calls B (Bob, D277). A zone folder with no
  manifest but packages one folder down takes those packages' scopes. A zone with no manifest anywhere is reached by
  every change (but an owned entry of documents alone, a document file or a folder of nothing else, is its own
  scope, D589), and a zone with nothing in the tree is not reached. A changed file in no zone's scope reaches no
  zone, except a `Cargo.lock`, which runs the zones holding the crates it changes when the landing knows its base
  (D486); a contract file still adds its consumers' zones (Bob, 2026-11-21, D615, creator #8297: "integration tests
  only the changed kit and the kits that touch it, never every kit"; it replaces the earlier rule that such a file
  ran every zone). `[land] reach = "chain"`
  restores the old rule (every path dependency followed through). zone-tool's record staleness still uses the full
  chain. A changed test file reaches only the zone that owns it. A reached zone runs only its test roots whose scope
  holds a changed file, with each Cargo crate directly under a two-port kit (`rust/`, and siblings such as
  FactExtractionKit's `rust-providers/`) a root of its own (D484; S-103), and the repo integration folder runs
  only the scripts that name a changed file. `[land] rit_selector` switches a team to the changed zone's ZIT group
  plus its callers' RITs (D491). Tests: `tests/integration/land-reach-direct.py`,
  `tests/integration/land-reach-lock.py`, `tests/integration/land-reach-narrow.py`.
- **Contract files** (v5 §4): `[land.contracts]` maps a repo-relative path or glob to the zones that consume it
  (`"<path or glob>" = ["<zone>", ...]`). A changed file equal to a key, or matching it by `fnmatch` (where `*` also
  crosses `/`), adds those zones to the reach, whatever the path reach finds. A consumer that is not one of the team's
  lanes is ignored. The owner needs no entry, since path reach already runs it. Tests: `tests/integration/land-contracts.py`.
- **Interface notice (A1):** a changed declaration with callers outside the zone (CodeGraph blast plus a
  declaration-line test) marks the work order interface; each affected zone is told once per work order and symbol,
  so a re-land does not repeat it (D253). Phase 1 pairs the fixes by hand with `land --with`. Arbitration is phase 2, not built.
- **team.json:** the zone guard and each launch read a lane's walls from `team/team.json`. Every role render copies
  the manifest's path, owns, job, test, role and guide into the lanes already there, so the two do not drift (D247).
- **The guard** is a config hook (`hook.codeteam-land.*` → `<git common dir>/codeteam-land-guard`, a
  `reference-transaction` hook), so it runs where a repo sets `core.hooksPath`. It admits a move of integration only
  forward and only of landings. The base branch moves only forward too, to any commit already on integration (a
  `promote`), whether or not every commit on the way is a landing: integration's history may hold commits adopted at
  the move to v5, and codegraph's first promote was refused on one (D288). A commit that is not on integration is
  still refused on base. `[land] allow_committers` names direct committers (none on any team since D249).
  `install-hook` writes it (D225).
  - `install-hook` also writes `<pattern> merge=union` for the append-only logs named in `UNION_LOGS`
    (`bin/codeteam-land`) to `<git common dir>/info/attributes`, so `wo-pull` and the landing's `merge --squash`
    keep both sides' new entries without a conflict (union-logs). The block runs from a start marker to an end
    marker. `install-hook` rewrites only codeteam's own lines in it and keeps a team's own rules (D253).
  - A union merge never warns, so two work orders that reuse an entry number merge cleanly; nothing checks
    entry numbers since the ceremony cuts (2026-11-24).
  - Config hooks need git 2.54+. An older git runs no hook, so the guard does not apply to it, and
    `codeteam-check-team` checks every git on the PATH (D247).
  - git's own `pack-refs`, `gc` or `maintenance` may delete a loose guarded ref when `packed-refs` holds it at the
    same value: the ref stays, packed (D247).
  - Known gap: git runs no hook when it deletes a ref that is only in `packed-refs`.

## 6. The API delta (at queue time)

Declarations on removed lines that no longer exist in the zone (CodeGraph query, `git grep -E` fallback with POSIX
classes), changed declaration lines, and declarations the base lacks; a declaration moved within the zone is
neither. It sets the docs bump (§7), rides Kong's review request when there is one, and never refuses by itself; removed or changed API, or an API check
that could not run, makes the work order blocking (§4) (D231).

## 7. Document versions, stamped at promote

`[land.docs] enabled = true`. Bookkeeping, never a gate (D231). No document is touched after a landing (D307,
replacing D304's per-landing docs work order):
- **At landing** the level each governed document (front matter `version:`) is owed is recorded in
  `land/docs-pending.jsonl`. The work order states it: a commit line `Doc-Level: major|minor|patch` (every governed
  document it changed) or `Doc-Level: <repo path> <level>` (that document; it wins), or `land <wo> --doc-level <level>
  [--doc <path>]`. With none stated, a version set by hand is left to the work order; otherwise the tool judges:
  MAJOR (API removed or changed) or MINOR (added) on the zone's SPEC and INTERFACE (its `<ZONE>_SPEC.md` and
  `<ZONE>_INTERFACE.md`, and the `*_SPEC.md` and `*_INTERFACE.md` the zone guard gives it outside `docs/_public`;
  D246), which move together, and PATCH for any other governed document that changed.
- **At `promote`** one documents-only work order, `docs-stamp-<hash>`: each document goes to the highest level owed
  since the last promotion, applied once to its version at that promotion (one already at or past that number is
  left), dated today. Each work order's entry (Kong's changelog line when written, else its first commit subject) is
  appended to `<STEM>_CHANGELOG.md` beside the document (one file for a zone's SPEC and INTERFACE; union merge,
  oldest first), and a `## Changelog` section still in a document moves there. Work orders landed earlier with a
  `Doc-Level` line are read too. The stamp lands at once and is promoted with the hash asked for when only documents
  landed after it; otherwise it reaches the base with the next promotion. A promotion never waits for it.
- **Dependent zones**: after a landing that changed a SPEC or INTERFACE, each zone that depends on it and has no open
  work order gets a line in `<its ledger>/reports/dependency-changes.md`; no message.
- `[land.docs] after` rebuilds published copies (moot: `make public-docs`);
- file references added to Markdown are checked for the file only (no line numbers); a missing one is told to the zone.

The `*_CHANGELOG.md` files, versions and dates are the tool's. The `CHANGELOG.md` files (`docs/CHANGELOG.md` and each
zone's or kit's) stay Nagatha's (S-48). Interface text: `docs/design/review-after-landing.md` §6.

## 8. The full suite, off the gate

After each landing the newest tip is checked in the team's full-suite tier, and nothing waits for it.

| Tier | Manifest | Where |
|---|---|---|
| alphallm (moot only) | `[land.alphallm]` host, path, suite, toolchain, keep, slow_ms, timeout_s | a clone of its own on alphallm, `~/bin/land-check` |
| local (everyone else) | `[land.validate] local = true`, path, suite, toolchain, timeout_s; or nothing (default: `<root>/land/validate` running `codeteam-land <m> full-suite`) | a clone on this Mac, `.git/land-check` |

- The local full suite (`codeteam-land <m> full-suite`) is the gate's own check (§4) run on every zone, in
  build-queue class `full`, in the gate's environment. So it runs the unit group only, leaves out `skip_tests`
  folders, gives all the zones' tests `tests_timeout_s` (900, removed by `SPEC-time-limits-2026-11-28.md`) together, and counts a zone's run that a time limit
  ended as UNFINISHED, not failed (D285, D288). A run with unfinished zones and no failing step is recorded as
  `pass` and marks the hash green: on 2026-11-09 codeteam's `9e89d3d` was recorded `pass`, and is in `land/green`,
  with five of its seven zones unfinished. The integration and validation groups are in no full run (§4). moot's
  alphallm suite is moot's own command and is not this check.
- `alpha-install` makes the clone and installs land-check (by rename, so a running check keeps its copy).
- The hash is pushed `--no-verify` to `refs/codeteam/check/<hash>` (a transport, not a product push). ssh runs in
  BatchMode with a timeout, so a push cannot hang (D246).
- land-check refuses on a toolchain mismatch (the `toolchain` commands' fingerprint, both sides, each hashed as one
  stream of stdout and stderr together, D247).
- It checks out with `-f`, cleans keeping build caches, `.codegraph`, `node_modules` and `keep`, and runs the suite.
- Only one local full suite runs at a time on this Mac, across every team. Each local check holds
  `run/full-suite-local.lock` in the codeteam checkout that runs it for the whole run, whether it was started by the
  results watcher, by a bisect or by `migrate check`. Several suites at once turned timing tests red and took the machine
  the leads and gates use. The wait for the lock has no limit, and `timeout_s` counts from the start of the run.
  alphallm checks take no lock.
- It appends a row to `land/results.jsonl` and keeps the whole log in `~/land-check-logs/<hash>.log`.
- Results watcher (in `queue-run`): pass marks the hash green (`land/green`). A fail is fixed forward (Bob, D280):
  nothing is searched, bisected or reverted automatically, whatever the machine's load. The orchestrator gets one
  REQUEST naming the failing lines and the work orders landed since the last passing run, to dispatch a fix to the
  zone that owns it. A run that fails with the same lines again is not told again (`land/fail-forward.json`); a pass
  clears that mark. Any other result (toolchain, error) is told to the orchestrator and Bob and marks nothing. On its
  first run after a move the watcher counts passes only (D242).
- `alpha-bisect <hash>` and `revert <wo>` stay as commands a person runs. A bisect run by hand reverts nothing, and
  tells the orchestrator, when the culprit is docs-only, when it passes on a second run (flaky), or when its parent
  was never green and fails too (an older failure) (D247).
- moot's suite runs every zone's test roots, carries on past a failure, and ends with `FAILED ZONES:`. Zones absent
  on the commit and folders with no test root are skipped (D228, D235).
- Slow-compile survey (alphallm): `slow_ms` warnings collected into `team-moot/land/slow-compile.md`; new sites are
  told to Orc-Moot (D228).
- `promote [hash]` moves base by fast-forward (§12, open item 5) to a hash on integration (default the newest green)
  whose full run passed. `promote [hash] --accept "<reason>"`, for the orchestrator only (`CODETEAM_SESSION=orc`),
  promotes a hash on integration (default its tip) whatever its full run said, and records the reason in landed.log
  and in the PUSHED notice: for a release held only by tests in the wrong group. Nagatha runs `promote` for the
  orchestrator but cannot use `--accept`. Uncommitted edits in the base checkout refuse a promote only when git would
  overwrite them, and git's message names the files (D287).

## 9. The queue

| Rule | |
|---|---|
| one per repo | `land/queue/<timestamp>-<wo>.json`; `queue` lists it |
| runner | `queue-run` under launchd (`service install`: `<prefix>.codeteam-land.<team>`, the prefix as SPEC-launchd-labels gives it, KeepAlive, ProcessType Interactive: D294, which found that Standard, D250's choice, runs a job and everything it starts at priority 20 with coalesced timers); polls every `poll_s` (15); lands nothing while `team/HALTED` exists |
| entries that cannot land | on each pass the runner, and `queue` when it lists, removes an entry whose work orders have all landed (a copy left when `land-next` renamed an entry while it was landing made codegraph's runner die at every start), and moves an entry naming a work order with no record, or an unreadable one, to `land/queue-stale/`, telling the orchestrator; neither stops the queue (D288) |
| notices | to zones, the orchestrator and Bob: started and not waited for, so a slow one never stops the runner (D246) |
| serial | one batch holds `land/lock` from stacking to landing |
| batch (A3) | every waiting entry that needs no review before landing, or whose review is in, up to `batch_max` (8), gated once; a failed batch is bisected to the first failing entry, which is bounced; the rest are gated again. Not while integration itself is red (next row) |
| red integration | when a batch's first failing step is the type check or the repo gates, those steps run on integration alone, once per integration hash (`land/base-ok` keeps a green one). This does not apply to a docs-only batch or a batch holding the fix. If integration fails too, and not by a timeout, the batch stays queued and nobody is blamed. `land/base-red.json` records the failure, the orchestrator is told once, `queue` shows RED, and only entries holding a work order marked `fixes-base` land. Moving integration clears it. Not covered: a red found only by zone tests, which are not rerun on integration alone (D263) |
| fix | `fixes-base <wo> [--off]`: the work order lands while integration is red. Its tree's builds run in build-queue class `pre`, ahead of every `dev` build: `codeteam-class` in its git dir is read by zone-tool `job submit` and codeteam-slot, and its queued dev jobs are moved (D263) |
| base-clear | `base-clear` forgets a red recorded by mistake; the next failing batch checks integration again (D263) |
| `--with` (A6) | a set lands together or not at all |
| order | by file name; `land-next <wo>` moves one to the front (refused for a work order that has landed or has no record, D288), `land-hold <wo> --because <reason>` parks one (a bare `land-hold` is refused), and `land-next` refuses a held one; `land-hold <wo> --release` releases it (land-hold-release, Coord-land #10815) |
| bounce | back to its lead with the record; queued again, it goes to the back |
| Kong late | past `review_timeout_min` (30) with a blocking work order unanswered, the orchestrator and Bob are told once; the queue moves on |
| Kong down | `land-one <wo> --skip-review`, the orchestrator's identity only; the gate still runs |
| features | `wo-tag <wo> --feature <name> [--fixes <id>]`, `land <wo> --feature <name> [--fixes <id>]`, `feature-done <name>` (§4, Review) |
| findings | `finding <feature> --wo <wo> [--wo ...] --zone --where <file:line> --severity 1\|2\|3 --kind spec\|architecture\|boundary\|layer\|security\|test\|comment\|other --what [--belongs]`, or `--same-as <id>`; `findings [<feature>] [--open] [--zone <zone>] [--json]`; `finding-drop <id> --reason`; `reviewed <feature>`; each run with `CODETEAM_SESSION` set |
| reports | `first-time [--days N] [--since <iso>] [--json]`; `layers [--ref <ref>] [--feature <feature>] [--json]` |
| revert | `revert <wo>`: a work order with the landing reverted, landed like any other |
| cancel | `land-cancel <wo> [--reason]`: out of the queue, under the lock; the work order stays and its zone is told (D247) |
| retire | `wo-retire <wo> [--force] [--reason]`: the tree removed, the branch kept as `refs/archive/wo/<wo>`, the record as `<wo>.retired.json`; refused while queued, and for a tree with uncommitted changes (untracked files included) unless `--force` (D247) |
| watchdog | `bin/codeteam-watchdog`, under launchd every 5 minutes, outside every loop (`codeteam-watchdog install`): for each team that is up, a loop heartbeat older than 10 minutes, or a queue runner launchd shows as not running, is told to Bob once per episode; a missing loop is started again (D248). It also sweeps the build queue. A queued slot job (cargo, swift, xcodebuild) whose process is gone is cancelled. Where the same build runs more than once in one tree, all but the newest are stopped, but only a process still running the job's tool. Test jobs are left alone. Each removal goes in `run/watchdog.log`, and more than three in one sweep are told to Bob (D260). Below 150 GB of free disk it also sweeps idle work order trees' build output (§2). Each folder removed goes in `run/watchdog.log`, and nothing about disk is told to Bob or any agent: the log is the only record (Bob, 2026-11-23, creator #14918, replacing D267's message below 50 GB) |

## 10. Who does what

| Who | v5 job | Role text |
|---|---|---|
| lead | one work order in its own tree | the catalog's request-lead (started by the coordinator) |
| coordinator | the zone's work orders, from `workcrews/<lane>`: starts a lead per work order, queues it with `land`, pulls with `wo-pull`; the landing gate is its lane receipt, it runs none of its own; tags features (`--feature`), says `feature-done`, lists its zone's open findings (`findings --open --zone`), queues fix-forwards with `--fixes` | `roles/zone-land.md` (to be removed with the v5.4 lane roles by runtime's v54-lane-role-dead, 2026-11-25) |
| Kong | `verdict` on blocking work orders (§4); reviews each feature after it lands, files findings, writes the changelog lines, runs `reviewed`; in its session folder | `roles/assistants/kong-land.md` |
| Nagatha | reviews each feature after it lands, with `layers --feature` and the full-suite results; when the orchestrator asks: the `CHANGELOG.md` files (their only writer, from Kong's lines; the `*_CHANGELOG.md` files, versions and dates are the stamp's, §7, S-48), then `promote` (never `--accept`, §8) | `nagatha-land.md` |
| Perkins (moot) | `verdict` with Kong on a security path; reviews each feature after it lands; as Nagatha's partner | `perkins-land.md` |
| orchestrator | routes, each FIX-FORWARD to `Coord-<zone>`; `finding-drop`; its own and the designer's edits land as `orc` work orders; `land-next`, `land-hold`, `--skip-review` | `LAND_ORC_BULLETS`, `landing_promotion` in `bin/codeteam` |

v1/v2 `push-up`, `pull-down` and `integrate` refuse for a team with `[land] enabled = true`. No rendered v5 role
file names push-up or pull-down; v2 teams' role files are unchanged (D221). Receipts by level (D234): request check
by coders and leads; the landing gate is the lane receipt; the background full suite is the integration receipt.

Process is team codeteam's. Every process, tool or setup request goes to creator as one REQUEST: what is wrong, the
evidence and the cost. That covers a change to a stage, a gate, a lane cut or a check rule, a team's setup, and a bug
in the tools. Creator lists it for Bob, and only what Bob approves is acted on. The mission never waits on it.

Mail between teams (D248): `codeteam2 say` hands a message that names another team to that team's own store. That
means `Orc-<Product>` of any kind, and `codeteam` or `Orc-Codeteam` with a REQUEST from a product team. It reaches that
team's orchestrator prefixed `[from team <product>]` and is recorded in the sender's store as forwarded.

Mail to `codeteam` or `creator` that is not forwarded is for the builder (the creator). It is appended to `$HOME/.local/state/ccdan/creator-inbox.log`
with a herdr notice for Bob, except an ANSWER from a session that is not a designer and does not mention the creator
(the patrol's answers and idle checks). That ANSWER stays recorded in the sender's store (D253).

## 11. Moving a team (`migrate`)

Order: halt, `plan`, `check`, (retire the integration worktree), `adopt`, `lanes`, `requests`, `reverts`, `retire`,
then `[land] enabled = true`, `install-hook`, `alpha-install`, `service install`, render the roles,
`codeteam-check-team`. Script: `~/devlop/scratch/move-team.sh <team> [known-failing zones]`.

| Step | What |
|---|---|
| `plan` | read-only counts: exchange vs integration, unpushed lane work, request worktrees, reverts, stashes |
| `check` | the full suite on exchange's tip, in the team's tier |
| `adopt` | integration := exchange's tip. Refuses when integration or base has a commit exchange lacks (merging it in must change nothing), and when the tip has no passing run. A tip whose only changes since a passing ancestor are docs counts as checked (D240). `--known-failing <zones> --reason` adopts a red run whose FAILED ZONES are all named, never marked green (D236) |
| `lanes` | a lane's diff since its last merge with exchange becomes `v2-<lane>`, cut from integration with the lane merged in; a conflict is left mid-merge for its lead and the step refuses once; a rerun skips existing work orders |
| `requests` | each v2 request worktree with work not on integration is registered as a work order in place; the rest are retired |
| `reverts` | each `revert(<zone>): take <sha> off exchange` becomes `v2-reland-<zone>-<n>` (n the smallest number no record holds; the record's `reland_of` keeps the reverted commit, and no commit id reaches the reland's message), the revert reverted, unlanded; conflicts left mid-revert (D233) |
| `retire` | every stash kept as `refs/archive/v2/stash/<n>`; lane and exchange worktrees removed (dirty ones kept and listed); branches archived under `refs/archive/v2/` (D232) |

A new team starts on v5 (`docs/new-team.md` §10a): no migrate.

## 12. Manifest reference

`[land]`: `enabled`, `integration`, `check`, `gates`, `test`, `prepare`, `prepare_key`, `batch_max`, `poll_s`,
`review_timeout_min`, `idle_hours`, `interface`, `interface_timeout_s`, `codegraph`, `seed_index`,
`docs_only_suffixes`, `step_timeout_s`, `tests_timeout_s`, `skip_tests` (globs of folders, §4), `reach` (`direct`, or `chain`: §5), `test_globs`, `rit_test`, `rit_selector` (§5), `allow_committers`, `guard_base`, `guard_ledger`, `revert_pattern`, `kong`, `orchestrator`,
`notify`, `bob_notify`. `interface_timeout_s`, `step_timeout_s` and `tests_timeout_s` are removed by
`SPEC-time-limits-2026-11-28.md`.
`[land.docs]`: `enabled`, `after`.  `[land.validate]` / `[land.alphallm]`: `local`, `host`, `path`, `suite`,
`toolchain`, `keep`, `slow_ms`, `remote_env`, `timeout_s`.  `[land.contracts]`: `"<path or glob>" = ["<zone>", ...]`
(§5).  `[land.review_after]`: `enabled` (true), `first_time_days` (7), `feature_wait_hours` (4), `security`, `formats`,
`owners`, `perkins` (§4, Review).  `[layers]`: `order`.
Lanes: `path`, `owns`, `test`. Elsewhere: `[root_links]`, `[env]`, `mode`, `base`.

## 13. Open items (from `team-codeteam/design/Designer-Codeteam/ledger/reports/codeteam-problems-2026-11-08.md`)

| # | Item | State |
|---|---|---|
| 1 | Walls had two sources: the guard and each launch read `team/team.json`, which nothing kept in step with the manifest | fixed: every render copies the manifest's lanes into team.json (D247) |
| 2 | Messages a team addressed to `codeteam` stayed in its own store | fixed: `say` hands mail that names another team to that team's store (§10, D248); mail for the builder goes to its own inbox (§10, D253) |
| 3 | No `land-cancel` for a queued entry; no `wo-retire` for one work order | built (§9, D247) |
| 4 | Bisect blamed without rerunning, including docs-only landings | fixed (§8, D247); the automatic bisect is gone since D280 |
| 5 | `promote` only fast-forwarded, and the builder committed on codeteam's main | decided (Q-27): the builder lands as `orc` work orders (D245); D249 was Bob's one exception |
| 6 | The toolchain fingerprint was hashed two ways (stdout+stderr vs the `2>&1` stream) | fixed: one stream both sides (§8, D247) |
| 7 | CodeGraph does not serve work order trees (coordinators start in a folder that is not a repo) | needs its own design |
| 8 | A dead loop reported nothing | fixed: `codeteam-watchdog` outside every loop (§9, D248) |
| 9 | Hook tests could reach the live team | fixed: `zone-tool test-one` runs a folder's tests without the session's `CODETEAM_*` and `HERDR_*` settings, except `CODETEAM_HOME`, the build queue's own, `CODETEAM_LANDING` and `CODETEAM_TEST_GROUP` (D248, D299) |
| 10 | Disk: warm clones grow per tree | `idle_hours` cleanup; `wo-retire` |
| 11 | Phase 2 (arbitration) and A4 (record closure) | not built |
| 12 | A slow notice killed the runner; the idle check walked whole trees (3 h 20 min on moot); an alphallm push hung 6 h; a whole-repo zone was tested at `DIR=.` (aimodel refused every landing); landing refused a zone's own reference docs | fixed (§2, §4, §5, §8, §9, D246) |
| 13 | Homebrew git 2.53, first on every PATH, ran no config hook, so the guard did not apply to it | Homebrew git is 2.56; `codeteam-check-team` checks every git (§5, D247) |
| 14 | Landing runners ran at background priority and starved at load 80-120 | `ProcessType Standard` (§9, D250). launchd reads it only at bootstrap, so a kickstart restart left five runners at background priority; all seven ran at standard from D254. Standard was itself too slow (priority 20, coalesced timers): every codeteam launchd job is `ProcessType Interactive` since D294 (§9) |
| 15 | forge's work order trees have no CodeGraph index, so every forge code work order is blocking (its interface check cannot run; same root as item 7) | open |
| 16 | Teams with no Perkins (aimodel, bench, codegraph, codeteam, tessera) get no security review after landing; a security path waits for Kong alone | open |
| 17 | Three kinds of test: the group parameter, the gate's unit-only run, the quiet-machine runs and the one pass over each repo's tests (§4) | built: the group parameter, the gate's unit-only run, records per group (D288, D299). Not built: any run of the integration and validation groups (nightly, before a promotion, the quiet machine). The local full suite runs the unit group only and passes with unfinished zones (§8). The pass over each repo's tests has begun in codeteam (unit-run splits for two model zones landed 2026-11-09); the other repos are not checked here |

## 14. Decisions taken after 11-06 (flip any)

| Decision | Alternative not taken | D |
|---|---|---|
| every team moves to v5; only moot uses alphallm, the rest a local clone | alphallm for all | 225 |
| lab teams: base is integration, landed in place | a separate integration branch | 225 |
| the guard is a config hook, guards base too, with named direct committers | a `.git/hooks` file (moot's hooksPath skips it) | 225 |
| the docs pass and API delta replace moot's push-checks a, e, h; docs-only landings run nothing | keep them in the gate | 231 |
| the gate runs each zone's test roots, a lane's own `test` when it has one | the template on every owned path | 238 |
| the gate's TMPDIR is the team's, like an agent's | the system's /var/folders | 239 |
| adopt accepts docs-only since a passing run; `--known-failing` only for named zones, never green | any red adopt; recheck after every docs commit | 236, 240 |
| a path lane's owns are its zone | owns only for `path = "."` lanes | 243 |
| the results watcher's first run counts passes only | replay every recorded run | 242 |
| full suite never in the gate | full suite per landing | 234 |
| the builder lands as `orc` work orders, and promote fast-forwards | promote merges | 245 |
| codeteam's gate has no repo gate (`gates = ""`): the zone tests already run what v2's push gate ran | the push gate as a second, serial pass | 249 |
| a gate step whose zone-test records all passed is a pass, whatever the client's exit (never a timed-out step) | the step's exit alone | 253, 255 |
| a failing full run on integration is fixed forward: no automatic bisect or revert, no load check (Bob) | bisect and revert the culprit (v5); hold above load 40 (D253) | 280 |
| entry numbers are not checked (the duplicate-number check was removed 2026-11-24) | union keeps both, silently | 253, 255 |
| moot's repo gate is push-checks b, c and d (Bob) | none until scoped (Bob, 11-07); b-d with f and g | 254 |
| a red integration stops its queue, blames nobody, and lets only its fix land (Bob) | hold the queue by hand; bisect against integration on every failure; tell Bob too | 263 |
| a review is not stale when only an append-only log moved | every landing resets every waiting review | 263 (restored by 308) |
| below 150 GB of free disk the watchdog removes the build output of work order trees idle 30 minutes | a lower `idle_hours` alone; one shared target per lane | 267 |
| a work order lands on the gate alone; Kong, Perkins and Nagatha review each feature after it lands and file fix-forward findings (Bob, five conditions) | Kong's verdict before every landing (v5) | 272 |
| blocking before landing: interface or API change, a check that could not run, a contract file, a security path, a data format or migration | review everything after landing | 272 |
| an untagged work order is a feature of one; a tagged feature waits for `feature-done` or 4 h after its last landing | a feature named at wo-cut (the worktree hook has none) | 272 |
| the gate tests the changed zones and their direct dependents only (Bob) | every path dependency followed through; CodeGraph callers per file | 277 |
| three kinds of test; the landing check runs the unit group only; integration and validation off the working machine, fixed forward (Bob) | every test of a reached zone in the gate; a timed check for slow tests at landing (work order slow-tests, withdrawn) | 281 |
| a zone's test run ended by a time limit with no failing test is unfinished, not a failure; the zones' tests get 15 minutes in all (Bob) | a slow test fails the gate and goes back to a coder; judging by the machine's load | 285 |
| the orchestrator may promote a hash whose full run did not pass, with `--accept "<reason>"` recorded in landed.log and the PUSHED notice; uncommitted base edits refuse only when git would overwrite them (Bob) | promote with no reason asked; the tool judging the kind of failure | 287 |
| the base branch may move to any commit already on integration; a queue entry that cannot land is removed or set aside and never stops the queue; the landing check asks for the unit group and `skip_tests` names folders that are no landing step | every commit on the way to base a landing; the runner dying on such an entry | 288 |
| every codeteam launchd job, the landing runners among them, is `ProcessType Interactive` (Bob's lead, measured) | Standard (D250, D254); Standard with LegacyTimers | 294 |
| `zone-tool test-one` passes `CODETEAM_TEST_GROUP` to the tests, and a non-unit value has its own record key and retry-guard group | one key term for both `GROUP` and `CODETEAM_TEST_GROUP`; mapping `GROUP` onto it in zone.mk; keeping every `CODETEAM_*` in test children | 299 |
| withdrawn (D308, Bob on Q-42; S-49): D302's verdict that stood for the reviewed tip. Back to D263: a verdict goes stale when integration moves on the order's files, append-only logs aside | keeping D302; a narrower rule for blocking files only (not wanted) | 308 |
| document versions, dates and changelog entries are stamped once at `promote` from the levels landings recorded; the work order states its level (`Doc-Level`) | a docs work order after every landing (D304) | 307 |
