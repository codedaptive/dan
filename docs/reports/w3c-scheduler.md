# W3c scheduler

Pass 1 used base `ee1280464` on `dan-w3c`. Pass 2 follows `a0fad2b24` and the ownership merge at `9bed6ea15`. All paths are relative to the assigned checkout.

## Second pass

- The loop and the path-loaded continue sweep both use `codeteam2.program.open_panes`. The old herdr birth, foreground, identity and process modules are gone. The macOS contract compared every digit of `ProcAdapter.birth` with libproc for the test process and a live child. Both matched.
- Missing `pane_id` or `process_info` raises `KeyError`. Four tick cases cover capture and delivery with each missing field. Mail stays queued. The pane contracts also verify strict decoding of both streams, inherited stdin and a fresh environment per call.
- Reload remains a live behaviour change. The loop opens the replacement through the injected factory and publishes it only after role rendering succeeds. Read and render failures retain the prior team.
- The loop owns the scheduler, its fixtures, mirror and transcript bindings, docs loader and moved tests. The ownership checker found zero overlaps and 178 unowned files outside `lib/` and `v2/`. A second check included the new binding and found exactly one owner for all 1,611 current files in those two trees.
- The extractor reads scheduler sources and bound environment keys, excluding shared fixtures. All eight reports matched regeneration. The interface check found zero missing items or documents with an isolated teams root. The v2 README, runtime lane guide and idle spec now point to the moved code.
- `share/codeteam_read_tail.py` was deleted. The path-loaded API stall check imports `dan.program.transcripts.read_tail`, which binds LocalFiles to the same `dan.team.read_tail` used by the loop. The unit tests use FakeFiles. The shared scheduler UTC fixture uses `dan.timefmt.stamp` and keeps fractional seconds.

| Check | Pass 1 | Pass 2 |
| --- | --- | --- |
| Unchanged program entries | 142 passed | 142 passed |
| v2 default | 1,859 passed, 277 skipped | 1,863 passed, 277 skipped, 2,027 subtests passed |
| v2 integration excluding socket binds | 2,128 passed, 8 deselected | 2,132 passed, 8 deselected, 2,395 subtests passed |

The full integration run again hit nine denied socket binds in the same eight deck methods described below. The Files, Proc and Panes contracts, layers, tail and stamp checks gave 198 passes and seven host skips. Interface extraction and environment tests gave 44 passes. The scheduler ownership and deck cache import traces still measured 9 and 11 links respectively using the method below.

## Sources and program bindings

| Old path | Destination |
| --- | --- |
| `v2/codeteam2/scheduler/` | `lib/dan/scheduler/` keeps 95 of 98 Python filenames. The initializer declares logic and exports no names. The next three rows account for the other files. |
| `scheduler/ts.py` | Deleted. Wall and monotonic time, sleeps and deadlines use Clock. Log and message formats use `dan.timefmt.stamp`. |
| `scheduler/model_turns_path.py` | `v2/codeteam2/program.py` binds both turn paths through `machine_path`. Overrides are read at use. |
| `scheduler/load_docs_queue.py` | `v2/codeteam2/docs_loader.py` still loads `bin/land_v55/docs_queue.py` by path when called. |
| `v2/codeteam2/start_or_hold.py` | `lib/dan/scheduler/start_or_hold.py`, used by start and tick. |
| `v2/codeteam2/moot_guard/` | The four readers and calls moved to `lib/dan/scheduler/`. Constants live with the scheduler and HTTP call. The old initializer and constants module are gone. |
| `v2/codeteam2/store/real_mail.py` | `lib/dan/policy/real_mail.py`, shared by the loop and CLI. |
| `lib/dan/manifest/seats.py` docs review lookup | `lib/dan/scheduler/runtime_docs_review.py`, next to its only production caller. |
| `scheduler/runtime_backup.py` shell command | `lib/dan/program/mirror.py` holds the push, retry and sweep command. The loop still selects branches, deadlines, environment and log. |

- The existing `v2/bin/codeteam2` dispatcher enters `codeteam2.cli`, which imports `open_runtime` from `v2/codeteam2/program.py`. It constructs `dan.ports.scheduler.SchedulerPorts` and `dan.scheduler.runtime.Runtime`. The other CLI edits only change imports. Deck, plugin and screen source are untouched.
- The program loads `bin/codeteam` by source loader and `share/codeteam_install_record.py` by path. The program binds the session ledger, legacy seat source, mirror settings, docs loader, screen readers, prompt transport, disk probe, turn paths and environment inputs. The unchanged CLI installs its creator sender. The scheduler imports none of the program, adapters or v1.
- `bin/codeteam-continue` and `bin/codeteam-type-all` take `identity_refused` from `dan.scheduler.identity_refused`. The former supplies it to the path-loaded `bin/land_v55/session/continue_tool/owner_refused.py` with the team's clock. The latter binds `open_runtime` and supplies its clock in dry-run mode. `v2/smoke/smoke_restart/run_restart_test.py` binds the same factory.
- Reload now calls the injected team factory. The former one-argument constructor no longer supplied the settings and ports required by W3a. A failed read or render retains the previous team.
- The regenerated `docs/interfaces/loop.md` includes `backup.log`, `CODETEAM_CTX_WINDOW`, `CODETEAM_MODEL_TURNS` and `CODETEAM_RESUME_TURN`.

## Duplicates and ports

The seven scheduler entries under Owed are cleared. The two helper readers use Files and team helpers. Idle cleanup uses seat paths, Git, Files, the activity ledger and Proc. Both mirror modules use the session Git port and the detached job uses Proc. Tick and patrol use the supplied ledger and lower logic.

The Replaces inventory no longer lists scheduler clock, open, read, stat, glob, lock, replace, launch or Git calls. `dan.team.read_tail` is shared with helper state. The transcript readers share JSON line decoding and typed content blocks in `dan.transcripts`. Both landing callers use one strict v5.5 boolean check. Tests share one UTC spelling and one expected compact sequence. The legacy Herdr and Store remain for independent callers outside W3c.

The Files, Git, SeatSource and Launchd contracts cover binary streaming, directory checks, truncation before a nonblocking lock attempt, short heads, remote lookup, inbox routing and a pending bootout. The current herdr label waits for removal before bootstrap. The retiring label checks once on refusal. Startup still polls 50 times at 200 ms. Turn publication holds the separate lock, writes a private file and replaces the record. The run lock and `heartbeat.tmp` keep their existing names.

## Ting inventory

Zero-based indices in `refactor-candidates-dan-2026-12-13.json`. These are source and test dispositions for W3c. Ting could not be rerun here.

| Index | Disposition |
| --- | --- |
| 1 | Removed the scheduler from the v2 cycle. The graph test enforces the order team, lists, patrol, scheduler, then v2 callers. |
| 2 | Replaced the scheduler's Herdr dependency with Panes. The program supplies TerminalPanes and Launchctl. |
| 3 | Helper opens use Files, shared helper readers and the bounded transcript tail. |
| 4 | Removed the scheduler-only moot guard package. The loop reads transcripts through Files and posts through Net with the original five-second timeout. |
| 5 | Injected MailStore. The program opens the team's SQLite database and log. |
| 6 | Moved the docs review seat lookup to its scheduler caller. |
| 7 | HerdrError comes directly from the common model. No transport re-export is used. |
| 11 | Removed flat-module dependencies, including the final start-or-hold caller. The agent check consumes team actions and the supplied turn path. |
| 12 | Patrol takes the supplied PatrolPorts, including the ledger and Git interfaces. |
| 14 | Background scan, model reads, backup log, run and liveness locks use Files. Both Popen sites use Proc. The disk probe also uses the injected Proc. |
| 22 | CLI and deck no longer participate in a cycle through the scheduler. The independent deck collection chain belongs to W3d. |
| 39 | Restart smoke uses the program factory. No smoke import enters the former scheduler initializer. |
| 44 | Replaced the three duplicated timestamp helpers in idle mode, refresh at point and refresh with `dan.testing.scheduler.utc_stamp`. |

## First-pass verification

Used `/opt/homebrew/bin/python3.15 -m pytest` at the worktree root with `CODETEAM_MANIFEST=`. Five deadline cases passed before the move. They pin gather order, idle and clear boundaries, ordinary and compact grace, stop backoff, and the ordered clear and resume stamps. Five more cases cover run exclusion and heartbeat publication, inbox order and archival, private turn publication, reload and the program's disk probe.

Sixteen files left `v2/tests/integration/`. Fifteen kept their names in `v2/tests/` and the shared docs review scenario moved to `lib/dan/testing/docs_review.py`. The other shared machinery is in `lib/dan/testing/scheduler*.py`. The CLI interleavings and ownership cases are in `test_cmd_scheduler.py` and `test_cmd_identity.py`. The shell checks are one parameterized program test in `integration/test_mirror_program.py`. The legacy SQLite history checks remain in `integration/test_store_recent.py`. The program bindings have separate tests in `test_loop_program.py`. No standalone Python or shell test driver was present in the old scheduler.

| Check | Before | After |
| --- | --- | --- |
| Unchanged program entries | 142 passed | 142 passed |
| v2 collected | 2,126 | 2,136 |
| v2 default | 1,493 passed, 633 skipped | 1,859 passed, 277 skipped, 2,027 subtests passed |
| v2 integration excluding socket binds | No W3c baseline run | 2,128 passed, 8 deselected, 2,395 subtests passed |
| Affected files, integration enabled | No W3c baseline run | 690 passed and 59 subtests passed |
| Layer checks and ten port contract suites | | 306 passed, 13 host-dependent skips |
| Continue and type-all regressions | | 27 passed |

The eight deck server methods in `test_deck_web_live.py` and `test_deck_web_served_page.py` require a listener. Running those eight separately produced nine socket bind failures with `PermissionError: [Errno 1] Operation not permitted`. The busy-port method checks both `127.0.0.1` and `0.0.0.0` in subtests. Pytest counted its parent as one pass and both subtests as failures. The contract skips comprise five Unix sockets, three loopback listeners, three launchd bootstrap cases, process listing and process priority. A concurrent program run timed out in `test_detached_zone_fallback`. The full unchanged suite passed on rerun. No live team or terminal was exercised.

`ccjin checks --json` validated 69 declarations. Program, runtime integration and the three v2 checks cover the new scheduler and ports. The layer allowlist is unchanged. A clean interpreter imported the runtime without loading codeteam2, adapters, program or fakes. All 33 scheduler conditions point at existing test functions.

### Import depth

`ccjin prove --plan` refused this checkout's Jin 1 `[[check]]` configuration because Jin 2 requires `[[runner]]`. As in W3b, a temporary pytest hook traced imports between checkout files, collapsed strongly connected components and counted edges from the test file. These counts approximate Jin without its registration data.

- The deepest scheduler example, `test_scheduler_unknown_owner.py`, fell from 12 links to 9. Its former chain reached the CLI, scheduler initializer, helper readers and v1 program. Its current path is the test → conftest → runtime → runtime_patrol → findings → lane_lines → lead_state → helper_state → _helper_end → record_text.
- Across the comparable files including W3d, the longest path went from 12 to 11 in `test_deck_cache.py`. In fresh interpreters the deck test measured 11, the scheduler test 9 and the new program binding test 9. Tracing all tests in one process also produced a 14-link path by combining deck's import of the program with the separate disk probe's call to the runtime factory. The deck test alone never made that call.
