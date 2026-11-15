# V55-23 test ownership audit — final-tree request check PASS

## Scope and evidence

Work order `v55-23-sort`, request #2803, released for cutting by Orc #2919. Audited tree/base: `a0d494584b605f3c5a551b2cb02976cd02ed2987`. Orc #2967 accepted the corrected 25 move / two stay classification on Nagatha's independently read evidence. Orc #2994 released the runner prerequisite and authorized execution. All 25 moves and 26 root anchors are complete. The builder's final integration-group request check is PASS with a matching current-code status; this is not a landing or promotion claim.

The test-scout proposed 25 zone-only files and two cross-zone stays. Nagatha read all 27 candidates fully and audited the first 50 individual-test rows. Two kinds needed correction and four citations were incomplete or nondeciding: six deficient answers, not six proven wrong kinds. Orc accepted the corrections without a replacement scout. Detailed evidence is in Nagatha's ledger reports `v55-23-first-50-audit.md` and `v55-23-scout-provisional.md`.

Ownership follows executed product code, not fixture labels or a patched function's name. The current manifest assigns `bin/codeteam-land`, landing modules outside `session/`, `bin/zone-tool`, and the named shared jj/walls helpers to zone (`teams/codeteam-jj.toml:83–102`); `bin/codeteam` and `bin/land_v55/session` belong to cli (:55–78).

## Per-file accepted disposition and current execution

Names have suffix `.py`. Source directory is `tests/integration/`; destination for each move is `zone/tests/integration/`. Deciding lines refer to the audited base, before relocation. “Moved” describes the relocation delivered by this work order, not evidence of landing.

| File | Accepted disposition / execution | Deciding import/call and outcome |
|---|---|---|
| land-alpha | Move / moved | :14 loads landing executable; :42 invokes it; :76–77 observes installed clone hook. |
| land-check-bytecode | Move / moved | :51 loads landing; :87 executes installed `sh .git/land-check`; :89–96 checks checkout/cache outcomes. |
| land-contracts | Move / moved | :75 calls actual landing `reach`, which calls real zone-tool `scope_dirs` (`bin/codeteam-land:744,756,764`). ZIT, not the scout's unit-shaped classification. |
| land-failing-tests | Move / moved | :34 loads landing; :50 runs a real shell; :63–78 checks failing-test reporting, including fake SSH delegating to the real shell. |
| land-fixes-b | Stays / untouched | :65 loads actual `bin/codeteam`; :191 calls `ct.sync_lanes`; :192–193 checks ownership outcomes. This crosses cli despite other zone-only cases. |
| land-fixes-c | Move / moved | :44 loads zone-owned zone-tool; :70 dispatches real `test-one`; :71–72 checks child output/exit. Mentioning v2 in prose is not a v2 execution edge. |
| land-fixes | Move / moved | :99 calls `zone_docs` with tracked Git/wall inputs; :106 creates an actual worktree; :120 calls `clean_idle`. |
| land-floor-clean-keep | Move / moved | :47 loads landing; :73 executes actual floor-clean shell and checks kept assets/build outputs. |
| land-itest-readd | Move / moved | :49 loads landing; :77 creates actual Git worktree; :82 observes checkout recreation. Exclusion helper at :81 is patched. |
| land-lab | Move / moved | :39 runs landing executable; :70–76 checks clone and actual Git hook refusal. Manifest-default case at :83–85 is unit-shaped. |
| land-own-base | Move / moved | :56 loads landing; :86/:118 create actual worktrees; :97–107/:118–134 check base/range/ancestry outcomes. |
| land-retire-unregistered | Stays / untouched | :61 loads actual manifest checker; :105 runs `main`; `bin/codeteam-check-manifests:28,31–32` loads/calls cli and landing Team constructors. |
| land-test-roots | Move / moved; kind follow-up | :19 loads landing; :46–60 calculates roots/commands; :79/:82 fake stage2/subprocess. Unit-shaped, not RITs; no unit migration authorized here. |
| land-unblock | Move / moved | :135 runs actual Git update-ref against installed hook; :158 calls actual queue-run, with shell/spawn at :99–102. |
| land-union-logs | Move / moved | :81 creates actual worktree; :89 performs actual merge; :100/:114 observes hook/configuration/attributes outcomes. |
| land-v52-sets | Move / moved | :57 sends actual SIGTERM; :65 calls actual `cmd_land`; checks exit/cleanup/handler restoration, not elapsed speed. |
| land-v54 | Move / moved | :76 cuts against real Git ancestry; :87 migrates durable rechecks; :110 computes actual review range; :136 exercises installed hook with real update-ref. |
| land-v55-bisect | Move / moved | :31 loads landing; :127–134 writes validation input, calls actual `validate_one` and checks durable finding/routing. Mock imports alone were not deciding evidence. |
| land-v55-folders | Move / moved | :131 cuts; :134 observes config before transport; :139–152 joins real Git identity and shared jj config writer (`bin/land_v55/jj_config.py:10–14`). |
| land-v55-guard | Move / moved; mixed-kind follow-up | :94 calls actual queue/Lock orchestration; :120–129 observes persisted Git refs; :335–342 joins migration, Git refs and recorded positions. Disabled case :105–112 is unit-shaped and shares fixtures. |
| land-v55-jj-config | Move / moved | :18 loads landing; :23 loads shared `codeteam_jj`; :30–42 uses actual Git. Fake jj at :67 is not the integration edge. |
| land-v55-jj-withdraw-real | Move / moved by builder under #3009 | :22 loads zone's real-jj fixture; :31 loads zone-owned withdrawal; :60 calls actual jj. Shared fixture stays untouched. |
| land-v55-landing | Move / moved | :32 loads landing; :38 loads zone-owned `codeteam_jj`. Fake transports at :66–67 do not establish cli/v2 execution. |
| land-v55-record-race | Move / moved; kind follow-up | :14 loads landing; :76 fakes folder removal; :113 fakes partial writes. Unit-shaped cases remain visible; no split/rewrite authorized. |
| land-v55-seat | Move / moved | :17 loads landing; :22 loads zone-owned jj helper; :89 creates actual Git worktree. Fake jj at :81 is not the integration edge. |
| land-v55-split | Move / moved | :40–49 loads two landing instances; :53 binds split modules to core namespace. No cli `session/` execution identified. |
| land-wo-cut-stale | Move / moved | :51 loads landing; :99 creates actual Git branch; :100 calls actual landing `main`. |

## Scout safeguard and kind follow-ups

The first-50 audit corrects row 5 (`land-contracts`) to ZIT and row 46 (`land-v55-guard` disabled branch) to unit-shaped. Rows 40, 42, 45 and 50 retain ZIT with replacement deciding evidence. Orc #2967 accepted these corrections; no replacement scout is pending.

Whole-file zone ownership does not make every contained case a ZIT. Unit-shaped rows 3, 19, 27–29 and 46, in `land-alpha`, `land-lab`, `land-test-roots`, `land-v55-guard` and `land-v55-record-race`, remain observations for Orc to route to zone after the move lands. Nothing here authorizes splitting fixtures or rewriting tests.

## Production-verbatim exclusions — unchanged

S-12 excludes these 20 files: `land-build-restore`, `land-guard-walls-glob`, `land-own-base-criss-cross`, `land-put-back`, `land-reach-declared`, `land-reach-direct`, `land-recheck-logs`, `land-record-atomic`, `land-set-boundary`, `land-slow-drop`, `land-slow-tests`, `land-stopped-by-signal`, `land-term-steps`, `land-v52-cutover`, `land-v52-fixes`, `land-v52-promote`, `land-v52-recheck`, `land-v52-restart`, `land-v52-review`, `land-v52-service`.

The scout proposed all except `land-reach-declared` as landing-only using loader/search evidence. Those proposals were not independently audited as complete execution graphs and are not certified upstream move instructions. `land-reach-declared` remains uncertain: cli/v2 fixture path names alone do not prove cross-zone execution. All 20 remain untouched; Orc owns upstream routing.

Five unlisted files remain outside this request: `land-v55-cut-paths`, `land-v55-findings-sent-back`, `land-v55-comment-only`, `land-v55-comment-only-squash`, `land-v55-change-naming`. No sibling-loader rewrite is authorized.

## Applied root anchors

Each applied content edit is solely `Path(__file__).resolve().parents[2]` to `parents[3]`, preserving the repository root after moving one folder deeper. Nagatha inspected the full rename diff for the mover's 24 files and then the final importer's rename diff: 25 moves, 26 anchor changes, no other test changes. The final importer has two anchors; each other file has one.

| Destination under `zone/tests/integration/` | Changed line |
|---|---:|
| land-alpha.py | 13 |
| land-check-bytecode.py | 19 |
| land-contracts.py | 15 |
| land-failing-tests.py | 14 |
| land-fixes-c.py | 20 |
| land-fixes.py | 22 |
| land-floor-clean-keep.py | 17 |
| land-itest-readd.py | 17 |
| land-lab.py | 11 |
| land-own-base.py | 19 |
| land-test-roots.py | 18 |
| land-unblock.py | 21 |
| land-union-logs.py | 17 |
| land-v52-sets.py | 16 |
| land-v54.py | 16 |
| land-v55-bisect.py | 16 |
| land-v55-folders.py | 20 |
| land-v55-guard.py | 20 |
| land-v55-jj-config.py | 17 |
| land-v55-jj-withdraw-real.py | 22, 31 |
| land-v55-landing.py | 17 |
| land-v55-record-race.py | 13 |
| land-v55-seat.py | 16 |
| land-v55-split.py | 16 |
| land-wo-cut-stale.py | 18 |

The builder made the final importer move and both listed anchors under Orc #3009. No helper, assertion, setup, manifest or runner changed.

## Release and resolved shared-fixture stop

Orc #2994 reports production D501 live at `2c38580`, enabling plain scripts in nested zone test groups. The work-order `zone/zone.mk:14` selects `$(CODETEAM_HOME)/bin/zone-tool`; inspected `CODETEAM_HOME` is `/Users/bob/devlop/codeteam`. This records Orc's deployment report and the selected path, not Nagatha's own deployment verification. The fork runner copy is not a prerequisite. No runner workaround is authorized or added.

The first mover stopped without edits under its earlier root-anchor rule. Orc #2998 authorized split execution; #3005 reports catalog `7411d99`/D504 permits a moved file's parent-count correction as part of its move. The current linked mover role confirms that permission at :22–25 and :38–39.

The fresh mover made 24 moves and stopped the remaining `land-v55-jj-withdraw-real.py` move under the separate shared-fixture clause (`test-mover.md:26–27`). That script :22–29 imports `jj_folders`, `_record`, `sandbox` and `zone_only` from `zone/tests/validation/test_codeteam_jj_real.py`; `sandbox` is defined there at :119. The mover initially moved this importer, then restored its path and both anchors after noticing that clause. Nagatha independently read the importer and fixture source and reported #3008 rather than bypassing the stop.

Orc #3009 resolved the question: the clause guards against copying or changing a helper, neither needed here. He retained all 25 files in this work order and directed the builder to perform the intact importer move and its two anchors, leaving the shared fixture in place. The builder did so and inspected its rename diff. All 25 authorized files are now moved together; there is no rescope, helper split, copied fixture or partial migration.

Historical path mentions are left intact in `docs/design/SPEC-branch-flow-v5.1.md:18–19,220`, `docs/reports/slow-4.md`, and `docs/RULINGS.md:647–650,681`.

## Check/test execution — matching final-tree request check PASS

The fresh mover reports these commands, with production `CODETEAM_HOME` retained:

```text
make -C /Users/bob/devlop/team-codeteam-jj/wo/orc/v55-23-sort zone-check DIR=zone CLASS=full MAKEFILES=/Users/bob/devlop/team-codeteam-jj/wo/orc/v55-23-sort/zone/zone.mk CODETEAM_SESSION=Nagatha TMPDIR=/Users/bob/devlop/team-codeteam-jj/integration/Nagatha/scratchpad ZONE_CHECK_CMD=/Users/bob/devlop/team-codeteam-jj/design/codeteam-jj/bin/py-syntax-check
make -C /Users/bob/devlop/team-codeteam-jj/wo/orc/v55-23-sort zone-test-one DIR=zone CLASS=full MAKEFILES=/Users/bob/devlop/team-codeteam-jj/wo/orc/v55-23-sort/zone/zone.mk CODETEAM_SESSION=Nagatha TMPDIR=/Users/bob/devlop/team-codeteam-jj/integration/Nagatha/scratchpad ZONE_CHECK_CMD=/Users/bob/devlop/team-codeteam-jj/design/codeteam-jj/bin/py-syntax-check
```

The mover reports `zone-check: clean` before restoring the shared-fixture importer. The default unit-group job `20261115-061704-87ccf8` was submitted before that restoration; its make process and subsequent exact job wait continued as the mover's background work. At the interim handback no PASS/FAIL had arrived, and both status reads returned `no record: run make zone-test or make zone-test-one`. Orc #3009 explicitly excludes this run from proof; no result of it is counted.

After all 25 moves and 26 anchors were in place, the builder ran the final-tree check:

```text
env CODETEAM_SESSION=Nagatha MAKEFILES=/Users/bob/devlop/team-codeteam-jj/wo/orc/v55-23-sort/zone/zone.mk TMPDIR=/Users/bob/devlop/team-codeteam-jj/integration/Nagatha/scratchpad ZONE_CHECK_CMD=/Users/bob/devlop/team-codeteam-jj/design/codeteam-jj/bin/py-syntax-check make -C /Users/bob/devlop/team-codeteam-jj/wo/orc/v55-23-sort zone-check DIR=zone CLASS=full
```

It returned `zone-check: clean`. The builder then submitted exactly one final-tree integration-group proof:

```text
env CODETEAM_SESSION=Nagatha MAKEFILES=/Users/bob/devlop/team-codeteam-jj/wo/orc/v55-23-sort/zone/zone.mk TMPDIR=/Users/bob/devlop/team-codeteam-jj/integration/Nagatha/scratchpad ZONE_CHECK_CMD=/Users/bob/devlop/team-codeteam-jj/design/codeteam-jj/bin/py-syntax-check CODETEAM_TEST_GROUP=integration make -C /Users/bob/devlop/team-codeteam-jj/wo/orc/v55-23-sort zone-test-one DIR=zone CLASS=full
```

The final make process completed with exit 0, queue job `20261115-062824-191360`. The builder read its complete output and `.test-record-a928957547f4.json`: `result: PASS`, `exit: 0`, `group: integration`, key `one zone owns= test-group=integration`, recorded at `2026-11-15T06:29:55-06:00`. The runner reports `test-one: 61 passed, 0 failed`; its pytest section reports `466 passed, 55 skipped`. These are different counting levels, not additive totals.

The output individually runs and reports `ok` for all 25 moved scripts, including the shared-fixture importer (`5 passed in 15.30s`). The builder then ran the same supported make environment with target `zone-test-status`, which reports `PASS … matches current code … one zone owns= test-group=integration`. It separately marks the earlier unit-group record stale; that run remains excluded under #3009. No final-tree source edits followed the integration submission; only this report and the builder's ledger changed.

This is the authorized `DIR=zone` integration-group request check, not a whole-product receipt or promotion. Landing is the next supported step. Unknown untracked `.codegraph/` is untouched. Orc owns later manifest-comment updates; the designer owns the R-31 amendment. The real-walls RIT remains sequenced after this landing.
