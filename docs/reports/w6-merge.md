# W6 merge verification

The two source inventories are [W6a](w6a-wujiflow.md#source-moves) and [W6b](w6b-share.md#module-and-caller-inventory). This report supersedes their pending cross-worker dependencies. The inputs were W6b `f113ba40f`, W6a `0d67899ed` and the golden ownership change `eb4b28bc6`. No commit was made.

## Merge resolution

- The entry keeps W6b’s package imports, shared files and process bindings. It builds W6a’s workflow from the same files and process adapters before loading the core. The restart rules keep both the retired share paths and the `lib/dan/` rule.
- The program and testing promises retain both sets of cases. The zone fixtures retain W6a’s workflow and command fixtures. W6b retired the disk probe fixture. The last path-loading fixture lost its only user in this merge.
- All 68 Jin checks retain W6b’s commands, plugin and environment. Coverage combines additions from both waves and removes retired paths. The 48 workflow checks and 38 review checks retain their respective package coverage.
- Three-way merging the ownership manifest retained both waves’ additions and all 14 new program golden paths. The interface generator read the prospective tracked tree, with empty external team and LaunchAgents directories. This checks repository references only.
- The linked worktree’s administrative directory was read-only. A private index and object store used the same checkout and Git input objects. Git refused a second merge while the first was pending. Since the sole house change was the manifest, its three-way merge used the common base, the W6 resolution and the house blob. The staging helper verifies the full tree before it asks Git to record both pending parents. It does not commit.

## Removed paths and entry routes

| Before | Merged behavior |
| --- | --- |
| `share/codeteam_jj.py` exposed Git to `share/codeteam_commit_of.py`. The exec-loaded `core/validation/cmd_promote.py` imported the latter locally. | Both files were deleted. Promotion calls `codeteam_jj.commit_of` on the entry’s workflow. `dan.wujiflow.revisions` rejects bare @ without a process. The Git port’s `verified_commit` runs the existing Homebrew Git with `rev-parse --verify -q <rev>^{commit}` and returns an empty string on a nonzero exit. |
| `share/codeteam_jj_git_noise.py` supplied the program’s zone rules. | `dan.zone.commit_state` calls `dan.paths.sparse.git_noise` directly. Zone and widen share the coverage comparison. Zone keeps literal sparse roots, while widen still normalizes trailing slashes and treats the empty root as covering all paths. |
| The JJ host loader and its namespace view served four computed sibling loaders. | W6b already moved hang to `dan.timefmt.hang`, pytest selection to `dan.program.kinds` and launchd to model jobs, services and its adapter. Time Machine now uses one module in `share/codeteam_tm.py`. Deleted the unused loader and its six loader-only tests. The two scanner tests still check present and missing quoted paths with a neutral filename. |
| `share/codeteam_ccwuji.py` opened `share/codeteam_stale_index_lock.py` by path. W6a’s entry then passed the latter as a callback. | Removed the callback and second implementation. The Wuji adapter checks the request branch, empty lock, holder and file identity through its ports. The history path retains land’s one-line notices for failed checks. |
| Retired direct imports used to put their source paths into restart discovery. | Explicit retirement entries for the JJ root, promotion lookup and stale lock preserve restarts when older services are promoted. The existing JJ prefix covers the other deleted siblings. |

The full [history reader table](w6a-wujiflow.md#land-access-inventory) and [share entry table](w6b-share.md#landing-entry-and-namespace) cover the other routes, including scripts, path loads, exec, bound modules, local aliases, plugin strings and settings. The new promotion reader adds one name to W6a’s 48. There is no executable loader reference or matching shell or plist caller. Historical reports, decisions, changelogs and recorded Jin input hashes retain original filenames.

## Ting disposition

The numbers refer to the supplied December 13 export. No new index was built.

| Index | Resolution |
| --- | --- |
| 8 | W5 removed the nested hook implementation directories. |
| 9 | Landing and Wuji share sparse matching in `dan.paths.sparse`. Zone now shares the literal comparison there too. |
| 10 | W6a moved locks, writes and command execution to ports. W6b moved queue and zone effects and injected the seven remaining landing command sites. This merge also removes the direct promotion subprocess and duplicate stale-lock reader. |
| 20 | Effort mode moved to hooks. |
| 21 | Restart seat-mark reads moved to hooks. |
| 24 | Hook entry effects moved to package logic and program bindings. |
| 25 | Harness readers moved to hooks. |
| 26 | Provenance readers and commands moved to hooks. |
| 27 | Zone guard uses package ownership and generated-file rules. |
| 28 | Watchdog and land share the launchd adapter. |
| 65 | One fake-files fix-folder test replaces two call helpers. |
| 82 | Narrow and widen observe waits through `dan.testing.wujiflow.HistoryCommands`. |
| 84 | The fake lock case covers main and linked worktrees together. |

## Verification

All directory runs used Homebrew Python 3.15 from the assigned checkout with an empty `CODETEAM_MANIFEST`. Contracts name the Python files explicitly. Counts are passed / skipped / failed / errors. The layers row overlaps unit. W6a’s two zone rows are summed, and its own contract total combines runs.

| Suite | W6a after | W6b after | Merged |
| --- | ---: | ---: | ---: |
| tests/program | 144 / 0 / 0 / 0 | 143 / 0 / 0 / 0 | 144 / 0 / 0 / 0 |
| v2/tests | 1900 / 241 / 0 / 0 | 1900 / 241 / 0 / 0 | 1900 / 241 / 0 / 0 |
| tests/unit | 1306 / 0 / 0 / 0 | 1341 / 0 / 0 / 0 | 1341 / 0 / 0 / 0 |
| tests/zone | 887 / 74 / 0 / 0 | 887 / 74 / 0 / 0 | 887 / 74 / 0 / 0 |
| zone/tests | 1328 / 340 / 1 / 0 | 1258 / 368 / 27 / 28 | 1322 / 340 / 1 / 0 |
| tests/runtime | 2820 / 26 / 10 / 19 | 2820 / 26 / 10 / 19 | 2820 / 26 / 10 / 19 |
| tests/buildq | 372 / 0 / 0 / 0 | 372 / 0 / 0 / 0 | 372 / 0 / 0 / 0 |
| tests/buildq_program | 11 / 0 / 0 / 0 | 11 / 0 / 0 / 0 | 11 / 0 / 0 / 0 |
| lib/dan/contracts/*.py | 327 / 13 / 0 / 0 | 304 / 13 / 0 / 0 | 329 / 13 / 0 / 0 |
| layers | Passed, count unspecified | 67 / 0 / 0 / 0 | 67 / 0 / 0 / 0 |

- V2 passed 2,027 subtests. Unit passed 17 subtests. The original program cases and goldens did not change. W6a’s added program case checks the workflow attributes used by the entry. A comparison against the W6a reader table found 49 names across 79 files, with only `commit_of` added.
- Zone passes reconcile to W6a’s 1,328 less W6b’s net three cases, less six deleted loader tests, plus two literal-root regressions and one promotion case. The two new contract cases run the Git verification promise against the adapter and fake.
- Comparison uses the full pytest node ID and status from [W6b’s 84 baseline rows](w6b-share.md#cases-requiring-the-external-environment). There were no new failing or erroring test IDs. All 29 runtime rows recurred in `tests/runtime/integration/test_v55_owner_gate.py`. The sandbox denied ps, child discovery and tmux sockets. The only zone failure was `zone/tests/integration/test_codeteam_disk_free_real.py::test_disk_free_gib_on_worktree`, which observed 0.0 GiB. The remaining 54 old zone rows did not recur. The real probes still need an unrestricted host.
- The layer allowlist is unchanged. The interface check reported eight lanes, zero missing items and zero missing documents. Ownership found 4,574 prospective paths, zero overlaps, and 164 unowned paths outside lib, v2 and program goldens. All 21 program goldens have an owner.
- The extra entry binding, v55 promotion, v52 restart and v52 promotion files passed 80 cases together. The four integration-group command cases passed separately, including the check that bare @ launches no Git process.

### Import depth

In isolated source subsets, Jin 2.0.4 recorded 18 passing cases at W6b and 33 after merging. The subsets included the promotion lookup, zone noise and stale lock cases, plus the merged revision tests. Jin’s default environment skipped the four integration cases and marked them as errors. A second recording set the integration group in the isolated root fixture and all four passed on both sides.

Using Jin’s recorded local import edges, counting from the test file and collapsing cycles, the maximum stayed at three links. Before, the promotion test reached the old commit reader, the JJ module and the model. After, the stale-lock test reaches model process, files and errors. The sparse rule went from one link to two through `dan.paths.sparse` and `dan.paths.argv`. The promotion test now gets the program through the wire fixture. Jin records no outgoing local import from that test file. This does not measure the full fixture stack. The broader W6a seven-link estimate and W6b five-link recording use different test sets. The program wiring fixture still composes real adapter code over fake ports for command assertions.
