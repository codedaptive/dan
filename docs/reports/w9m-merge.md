# Dan W9M integration and verification

On 2026-12-14 the working tree on `dan-w9m` at `30a400608` received the three branch deltas in order. Three-way application used temporary Git state so the working tree contains the result without merge commits or staging.

| Source | Integrated work |
| --- | --- |
| `dan-w9b` at `3a0626600` | 198 Jin 1 landing modules → 68 modules under `lib/dan/landing`. Per-team Jin 2 proof and publication checks coexist with Jin 1 receipts. The base’s publication fix-forwards and manifest switch survive. |
| `dan-w9c` at `8e946e7f8` | 40 shared modules → `dan.integration`, `dan.review` and adapters. The [close-out inventory](w9c-closeout.md) lists the module paths and 18 duplicate groups. |
| `dan-w9e` at `716ebb1a7` | Rebuilt non-landing tests, shared Git, Jin and Wuji fixtures, and split layer checks. The [worker report](../../tests/W9E.md) gives the details. |

## Finishing work

- `bin/codeteam-land` now imports the CLI and `dan.program.landing.open_landing`. The old `bin/land_v55` directory and its binding machinery are gone. `lib/dan/program/landing_commands.py` assembles the verb table. The program creates per-invocation state and provides both Jin clients declared in `lib/dan/ports/landing.py`.
- Removed the separate landing job and folder binding modules, duplicate namespace inventories and path-loaded loop lookup. Documentation jobs live in `dan.landing.documents.jobs`. The queue uses `dan.program.land_queue`. The two graph consumers share the result limit and completeness check in `dan.testsel.graph`. SQLite symbol lookup and its in-memory counterpart share the index port contract.
- Deck discovery in `dan.deck.collect._no_git` and `git_dir` → `dan.ports.git.RepositoryNames.checkout_name`, implemented by GitAdapter and FakeGit. The deck session uses that reader for ordinary and linked checkouts. Common origin and directory naming rules live in `dan.paths.git`. This removes the deck’s temporary replacement of the runtime reader.
- The [landing ledger](../../tests/W9M.md) records 109 remaining scripts, including seven retired setup files, and 22 other dependent test modules. It also identifies 25 conversions already present on the input branches. The four new batch, documentation, review-command and transition modules supplied 181 passing cases. The independent recovery suite remains in place.
- Converted the 17 broken program cases to module-based checks. Removed setup links to the retired directory in two disposable checkout fixtures. The entry-point smoke test and all expected golden files are unchanged.
- Updated Jin’s roots, package promises, ownership and the [917-row index](w9c-conditions-for-tests.txt). All 84 Dan packages have a CONDITIONS file. All 1,971 test references in those files resolve. The layer allowlist is empty.

## Single timed run

The Mac ran Homebrew Python 3.15 from the worktree root with an empty CODETEAM_MANIFEST, plugin autoload disabled and no pytest cache. The 12 Jin roots were divided among 39 disjoint pytest selections with up to 16 concurrent workers. Wall time includes starting pytest, collection, setup, calls and teardown. The program directory ran once.

| Measurement | Result |
| --- | ---: |
| Full wall time | 52.117 s |
| Distinct cases in the timed run | 11,898 |
| Passed | 11,866 |
| Failed | 8 |
| Fixture errors | 8 |
| Skipped | 16 |
| Additional passing subtests | 1,233 |
| Program cases | 177/177 |
| Entry argv and output goldens | 90/90 |
| Layer suite | 99/99 |

The eight failures were stale warm-entry, ownership and kind-selection expectations. The eight errors came from missing imports of the parameterized foreground and bootstrap-retry fixtures. Six timestamp cases still gated on the old integration environment and lacked an injected file store. Those cases now use shared fake files. The two restored fixtures expand eight unresolved cases into sixteen adapter and fake cases.

The focused repair run passed all 63 cases in 0.46 s. The layer suite passed again in 1.32 s. Replacing the affected outcomes in the original results gives **11,896 passing and 10 skipped across 11,906 cases**, including 410 passing port contracts and 10 skipped. This is combined evidence. There was no second full run. The host denied five Unix socket cases, three launchctl bootstraps, one process listing and one priority change.

### Slowest ten

JUnit seconds include setup and teardown. Concurrent workers share machine resources. Of the 71 cases over one second, 42 were program checks and 29 were adapter contracts. No other case exceeded one second. The one-second target remains open for these boundary tests.

| Seconds | Case |
| ---: | --- |
| 21.713 | `tests/program/test_child_entries.py::test_detached_zone_fallback` |
| 21.233 | `lib/dan/contracts/test_ccjin.py::test_proof[ccjin]` |
| 19.810 | `lib/dan/contracts/test_wuji.py::test_paused_zone[ccwuji]` |
| 14.051 | `tests/program/test_service_entries.py::test_review_record_loads_zone_tool` |
| 13.763 | `lib/dan/contracts/test_wuji.py::test_conflict[ccwuji]` |
| 12.952 | `lib/dan/contracts/test_wuji.py::test_publication[ccwuji]` |
| 12.689 | `tests/program/test_child_entries.py::test_slot_exec_records_exit` |
| 12.348 | `tests/program/test_child_entries.py::test_tool_imports[bin/py-syntax-check-0-]` |
| 11.077 | `lib/dan/contracts/test_wuji.py::test_fold[ccwuji]` |
| 9.788 | `lib/dan/contracts/test_wuji.py::test_partners[ccwuji]` |

## Remaining structure

Literal matching lines in bin, lib, share, tests, zone and v2, without following directory symlinks. A line can match multiple terms. The search found 2,072 distinct matching lines, 1,911 in Markdown, especially migration inventories, decisions, specifications and the conversion ledger.

| Term | Non-Markdown | Markdown | Meaning outside Markdown |
| --- | ---: | ---: | --- |
| `host.` | 8 | 20 | HTTP host normalization, prose and fixture filenames. No namespace proxy reads. |
| `exec(` | 0 | 0 | None |
| `spec_from_file_location` | 3 | 2 | Layer checker and its rejection tests |
| `SourceFileLoader` | 2 | 3 | Layer rejection tests |
| `sys.path.insert` | 10 | 0 | Nine v2 bootstrap, tool and smoke lines, plus the fake launchctl script |
| `land_v55` | 78 | 1,504 | Manifest feature predicate, variables, restart compatibility and test data |
| `share/codeteam_` | 60 | 425 | Old-checkout restart detection, dependency scanning and their fixtures |

The two runtime references to the retired landing directory in `lib/dan/landing/validation/restarts.py` recognize deletions during promotion from older revisions. Four more directory strings are test inputs. No program imports from that directory. Old shared paths in `lib/dan/integration/program_modules.py` and the restart logic still identify dependencies of previously launched services.

The ten path insertions are in `v2/bin/codeteam2:21`, `v2/codeteam2/__init__.py:9`, `v2/tools/agentgap.py:8`, `v2/tools/statuscount.py:15,17`, `v2/smoke/run.py:20`, `v2/smoke/restart_test.py:22`, `v2/smoke/smoke_run/run_smoke.py:58`, `v2/smoke/smoke_restart/run_restart_test.py:32` and `zone/tests/fake-launchctl:6`.
