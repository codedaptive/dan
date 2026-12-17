# W3b patrol and caller inventory

Base `cc9505388` on `dan-w3b`. Paths are relative to this checkout.

## Module moves

The table covers every deleted source and test file. Of 49 flat modules, 48 moved or were folded into another module.
`v2/codeteam2/start_or_hold.py` stays with W3c because only scheduler start and tick call it.
It now imports both decisions from `dan.policy`.

| Old path | New path |
| --- | --- |
| `bin/land_v55/session/api_resume/land_v55.py` | `lib/dan/manifest/landing.py` |
| `bin/land_v55/session/roles/landing.py` | `lib/dan/manifest/landing.py` |
| `bin/land_v55/session/roles/landing_branch.py` | `lib/dan/manifest/landing.py` |
| `v2/codeteam2/agent_check_action.py` | `lib/dan/policy/agent_check_action.py` |
| `v2/codeteam2/agent_check_alert.py` | `lib/dan/team/agent_check_alert.py` |
| `v2/codeteam2/agent_check_resume.py` | `lib/dan/team/agent_check_resume.py` |
| `v2/codeteam2/allowed_agents.py` | `lib/dan/policy/allowed_agents.py` |
| `v2/codeteam2/check_agents.py` | `lib/dan/team/check_agents.py` |
| `v2/codeteam2/clear_wake.py` | `lib/dan/team/clear_wake.py` |
| `v2/codeteam2/end_resume_turn.py` | `lib/dan/team/resume_turn.py` |
| `v2/codeteam2/helpers/_first_prompt.py` | `lib/dan/team/first_prompt.py` |
| `v2/codeteam2/helpers/_helper_end.py` | `lib/dan/team/_helper_end.py` |
| `v2/codeteam2/helpers/_helper_scan.py` | `lib/dan/transcripts/helper_scan.py` |
| `v2/codeteam2/helpers/_helper_waits.py` | `lib/dan/team/_helper_waits.py` |
| `v2/codeteam2/helpers/_prompts_name.py` | `lib/dan/team/prompts_name.py` |
| `v2/codeteam2/helpers/_record_text.py` | `lib/dan/transcripts/record_text.py` |
| `v2/codeteam2/helpers/earlier_sids.py` | `lib/dan/transcripts/earlier_sids.py` |
| `v2/codeteam2/helpers/helper_meta.py` | `lib/dan/team/helper_meta.py` |
| `v2/codeteam2/helpers/helper_state.py` | `lib/dan/team/helper_state.py` |
| `v2/codeteam2/initial_agents.py` | `lib/dan/transcripts/initial_agents.py` |
| `v2/codeteam2/judged_rows.py` | `lib/dan/patrol/judged_rows.py` |
| `v2/codeteam2/lane_lines.py` | `lib/dan/patrol/lane_lines.py` |
| `v2/codeteam2/lane_session.py` | `lib/dan/policy/lane_session.py` |
| `v2/codeteam2/lead_state.py` | `lib/dan/patrol/lead_state.py` |
| `v2/codeteam2/open_work_order_leads.py` | `lib/dan/patrol/lead_state.py` |
| `v2/codeteam2/own_since.py` | `lib/dan/policy/own_since.py` |
| `v2/codeteam2/own_work_time.py` | `lib/dan/patrol/own_work_time.py` |
| `v2/codeteam2/own_work_tree.py` | `lib/dan/team/own_work_tree.py` |
| `v2/codeteam2/patrol/__init__.py` | `lib/dan/patrol/__init__.py` (kind only, re-exports removed) |
| `v2/codeteam2/patrol/constants.py` | `lib/dan/model/patrol.py` |
| `v2/codeteam2/patrol/disk_warning.py` | `lib/dan/policy/disk_warning.py` |
| `v2/codeteam2/patrol/findings.py` | `lib/dan/patrol/findings.py` |
| `v2/codeteam2/patrol/landing_work_orders.py` | `lib/dan/policy/landing_work_orders.py` |
| `v2/codeteam2/patrol/latest.py` | `lib/dan/patrol/latest.py` |
| `v2/codeteam2/patrol/record.py` | `lib/dan/patrol/record.py` |
| `v2/codeteam2/patrol/review_requests.py` | `lib/dan/policy/review_requests.py` |
| `v2/codeteam2/patrol/review_waits.py` | `lib/dan/patrol/review_waits.py` |
| `v2/codeteam2/patrol/running_lands.py` | `lib/dan/patrol/running_lands.py` |
| `v2/codeteam2/patrol/stalled_work_orders.py` | `lib/dan/patrol/stalled_work_orders.py` |
| `v2/codeteam2/patrol/unanswered_requests.py` | `lib/dan/policy/unanswered_requests.py` |
| `v2/codeteam2/patrol/waiting_reviews.py` | `lib/dan/patrol/waiting_reviews.py` |
| `v2/codeteam2/patrol_landing.py` | `lib/dan/patrol/patrol_landing.py` |
| `v2/codeteam2/patrol_squash_held.py` | `lib/dan/patrol/patrol_squash_held.py` |
| `v2/codeteam2/patrol_stalled_waits.py` | `lib/dan/patrol/patrol_stalled_waits.py` |
| `v2/codeteam2/patrol_text.py` | `lib/dan/model/patrol.py` (callers use TEXT directly) |
| `v2/codeteam2/queue_refusals.py` | `lib/dan/patrol/queue_refusals.py` |
| `v2/codeteam2/read_resume_turn.py` | `lib/dan/team/resume_turn.py` |
| `v2/codeteam2/reports.py` | `lib/dan/lists/reports.py` |
| `v2/codeteam2/resume_cancelled.py` | `lib/dan/policy/resume_cancelled.py` |
| `v2/codeteam2/resume_turn_holder.py` | `lib/dan/policy/resume_turn_holder.py` |
| `v2/codeteam2/resume_turn_open.py` | `lib/dan/policy/resume_turn_open.py` |
| `v2/codeteam2/resume_turn_path.py` | `v2/codeteam2/program.py` (turn selection in check_agents) |
| `v2/codeteam2/retired_work_orders.py` | `lib/dan/patrol/retired_work_orders.py` |
| `v2/codeteam2/say_unknown.py` | `lib/dan/team/say_unknown.py` |
| `v2/codeteam2/sender_refusal.py` | `lib/dan/team/sender_refusal.py` |
| `v2/codeteam2/session_agent_file.py` | `lib/dan/team/session_agent_file.py` |
| `v2/codeteam2/squash_held.py` | `lib/dan/patrol/squash_held.py` |
| `v2/codeteam2/staff_starts.py` | `lib/dan/policy/staff_starts.py` |
| `v2/codeteam2/staged_trees.py` | `lib/dan/patrol/staged_trees.py` |
| `v2/codeteam2/stalled_waits.py` | `lib/dan/policy/stalled_waits.py` |
| `v2/codeteam2/start_held.py` | `lib/dan/policy/start_held.py` |
| `v2/codeteam2/start_resumes.py` | `lib/dan/policy/start_resumes.py` |
| `v2/codeteam2/starving_lane.py` | `lib/dan/policy/starving_lane.py` |
| `v2/codeteam2/take_resume_turn.py` | `lib/dan/team/resume_turn.py` |
| `v2/codeteam2/team_idle.py` | `lib/dan/patrol/team_idle.py` |
| `v2/codeteam2/turn_since_start.py` | `lib/dan/policy/turn_since_start.py` |
| `v2/codeteam2/up_start.py` | `lib/dan/team/up_start.py` |
| `v2/codeteam2/update_resume_turn.py` | `lib/dan/team/resume_turn.py` |
| `v2/codeteam2/wait_rows.py` | `lib/dan/policy/wait_rows.py` |
| `v2/codeteam2/wait_rows_parked.py` | `lib/dan/policy/wait_rows_parked.py` |
| `v2/codeteam2/waits_resume_turn.py` | `lib/dan/team/resume_turn.py` |
| `v2/codeteam2/wake_run.py` | `lib/dan/team/wake_run.py` |
| `v2/codeteam2/work_order_records.py` | `lib/dan/patrol/work_order_records.py` |
| `tests/integration/test_v2_patrol_cli_fresh_leads.py` | `v2/tests/test_v2_patrol_cli_fresh_leads.py` |
| `v2/tests/integration/test_check_agents_resume.py` | `v2/tests/test_check_agents_resume.py` |
| `v2/tests/integration/test_helper_state.py` | `v2/tests/test_helper_state.py` |
| `v2/tests/integration/test_import_order.py` | `v2/tests/test_patrol_import_order.py` |
| `v2/tests/integration/test_patrol_queue_refusals_findings.py` | `v2/tests/test_patrol_queue_refusals_findings.py` |
| `v2/tests/integration/test_quiet_judges_lanes.py` | `v2/tests/test_quiet_judges_lanes.py` |
| `v2/tests/integration/test_quiet_judges_waits.py` | `v2/tests/test_quiet_judges_waits.py` |

## Program and loader bindings

- `v2/codeteam2/program.py` loads v1 once and binds the filesystem, clock, process, seat, ledger and Git adapters. Both Git adapters copy the environment at import. The branch log uses the session Git search path. Worktree checks use the caller’s ordinary Git path. The resume-turn override is sampled on each check.
- `bin/land_v55/session/__init__.py::bind` supplies `landing`, `landing_branch` and `land_v55` from `dan.manifest.landing` to the existing host namespace.
- Path-loaded `bin/land_v55/session/runtime/_constants.py` takes `PATROL_IDLE_MIN`, `PATROL_DEAD_MIN` and `WAIT_STAGE` from `dan.model.patrol`.
- Path-loaded `bin/land_v55/session/runtime/_lead_paths.py` and the ledger fake use the same candidate order from `dan.paths.lead_trees`.
- Path-loaded `bin/land_v55/session/runtime/lane_states.py`, `_row_waits.py` and `lead_states.py` use `dan.policy.ledger` for parsing, token selection, waits and classification. The host still returns the six-field tuple to v1. The adapter returns `dan.model.patrol.LaneStates` and `BranchLeftovers` to v2.
- `v2/codeteam2/plugin/main.py` supplies the existing launch and notification functions to `wake_run`. The scheduler uses `TEXT` directly. Remaining imports of the program are itemized in `lib/dan/CONDITIONS.md`.

## Duplicate removal

The files port owns physical lines, path resolution, directory reads, exclusive locks and atomic publication.
Resume-turn updates share one read/modify/write operation. Patrol reuses the previous-round reader, review rows,
ledger parsing, helper metadata and tip time. Git history supplies the count and log. The clock supplies waits
and timestamps. Process enumeration uses Proc. The session ledger owns round boundaries and v1 evidence.
The fake ledger and v1 use one row classifier. The fake looks up each helper by transcript and agent ID.
The agent checker supplies the timestamp parser to `dan.transcripts.initial_agents` so the two pure packages stay independent.
The shared fixtures in `dan.testing` build worktrees, mail and lane evidence, review records and stagger observations.

## Ting evidence

These are zero-based indices in `refactor-candidates-dan-2026-12-13.json`. Dispositions come from source inspection and import tests. Ting could not run in the sandbox.

| Index | Original evidence | Change |
| --- | --- | --- |
| 1 | Flat package → patrol → flat package | Removed the patrol import hub. Lane readiness comes from the model. The graph test checks patrol → lists → team and no return edge. |
| 3 | Helper readers called open | First prompt, stop and prompt matching stream Files lines. Helper state uses a bounded Files read and the transcript decoder. The historical tail_lines file was already absent at the W3b base. |
| 11 | Six flat file and process sites | Agent records and resume records use Files. Own-work time, root detection and stalled-wait timestamps use Git ports. |
| 12 | Patrol latest and running lands | Latest uses Files. Running lands uses Proc for the process list. |
| 22 | CLI → deck → combined v2 component → transport → herdr | Removed patrol from the component and eliminated the flat-to-transport edge. Deck internals remain with W3d. |
| 39 | Smoke → smoke_run → combined v2 component → transport → herdr | The same component and edge are gone. Smoke and transport were unchanged. |

The separate store candidate (5) lists patrol as a former dependent. Patrol now receives MailStore. The store implementation is outside W3b.

## Second review

| Item | Change and evidence |
| --- | --- |
| 1 | Regenerated `docs/interfaces/loop.md` and `runtime.md`. The extractor and checker used an isolated team directory populated from the shared v4 catalog’s required and guard hooks. Both the worktree index and a temporary index including new Python sources checked clean across eight lanes, with zero missing items and documents. |
| 2 | Corrected the clock, report and squash comments. Stagger and start tests passed 19 cases, deck task lists 9 and squash records 25. |
| 3 | The eight patrol contract cases passed across the session adapter and fake, including one lane under two transcripts, no transcript and the one-day boundary. Three branch audit tests passed. The remaining v1 calls are listed under Owed in `lib/dan/CONDITIONS.md`. |
| 4 | Both native error names passed `test_agent_check_logs_native_read_error`. A separate check compared each entire log line with the original error from a local read in a temporary directory. |
| 5 | Documented both Git environment snapshots in `lib/dan/CONDITIONS.md`. A process-local probe changed an environment variable after import and confirmed neither adapter saw it. |
| 6 | Both fresh-lead tests passed under `v2/tests`. |
| 7 | All 15 agent listing replay cases passed under the new transcript import. |
| 8 | Both team graph tests passed. An isolated copy accepted cache-only folders and rejected a nested Python file in each retired folder. |

## Verification

Ran pytest with `/opt/homebrew/bin/python3.15` and an empty `CODETEAM_MANIFEST`. Counts exclude subtests unless stated.

| Scope | Base | W3b first pass | W3b second pass |
| --- | --- | --- | --- |
| Unchanged `tests/program` | 131 passed | 131 passed | 131 passed |
| `v2/tests` collected | 2,116 | 2,121 | 2,126 |
| `v2/tests` default | 1,298 passed, 818 skipped | 1,488 passed, 633 skipped | 1,493 passed, 633 skipped |
| `v2/tests` integration, excluding the eight socket-dependent methods | 2,108 unaffected methods by subtraction | 2,113 passed, 8 deselected, 2,395 subtests passed | 2,118 passed, 8 deselected, 2,395 subtests passed |
| Matched set of 48 affected test files, integration group | 633 passed, 38 subtests passed | 633 passed, 38 subtests passed | 636 passed, 38 subtests passed |

The original full integration run reported 2,109 passes and nine failures. The busy-port method contributes a passing parent and two failing address subtests. Both W3b passes reproduced the same nine failures, each a denied bind. The final run tested those eight methods separately from the other 2,118. The eight methods that still need an unsandboxed run are listed below.

- `v2/tests/test_deck_web_live.py` — `LiveServerTests.test_binds_only_loopback`, `LiveServerTests.test_requests`, `LiveFileLookupTests.test_paths_outside_the_served_files_are_not_found`, `PortZeroTests.test_port_zero_prints_the_port_the_server_bound`, and `BusyPortTests.test_busy_port_returns_one_line_naming_port_option` for both `127.0.0.1` and `0.0.0.0`.
- `v2/tests/test_deck_web_served_page.py` — `ServedPageTests.test_every_linked_asset_and_import_answers`, `ServedPageTests.test_no_external_url`, and `ServedPageTests.test_page_is_served_with_motion_off`.

The first-pass layer, contract and focused regression run passed 252 cases. The sandbox blocked one real process-descendant check and five Unix-socket pane checks. Four v1 runtime patrol tests passed separately. Independent fresh interpreters imported patrol, lane lines, lead state and findings without loading the program or adapters.

The second pass ran the layer suite and Files, Git and Ledger contracts together (159 passed), the v1 lane and patrol regressions separately (45 passed), and the queue refusal integration tests (4 passed). The layer allowlist and all program tests are unchanged.

### Import depth

The checkout’s `ccjin` 0.5.8 validated all 68 check declarations. The separate `ccjin` 2.0.3 depth tool refused the Jin 1 `[[check]]` configuration in `prove --plan`. A temporary pytest hook traced runtime imports between checkout Python files, collapsed each strongly connected component and counted links from the test file. This approximates the Jin measure without its registration data. Across the 48-file run, the longest path fell from 13 to 11 links. Separate per-file runs verified the following examples.

- `test_patrol_queue_refusals_findings.py` fell from 13 to 7. Its old path went through scheduler, the patrol hub, judged rows and the v1 loader. Its current path is the test → testing/patrol → ports/patrol → ports/proc → model/process → model/files → model/errors → model/history.
- `test_patrol_review_requests.py` fell from 12 to 11. The remaining path is the test → v2 conftest → scheduler → _dead_helpers → waiting_helpers → program → adapters/git → ports/proc → model/process → model/files → model/errors → model/history. This reaches the scheduler wiring that W3c owns.
