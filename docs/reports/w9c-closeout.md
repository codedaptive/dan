# Dan w9c change inventory

Worktree `/Users/bob/devlop/dan-w9c` on `dan-w9c` at `30a400608`. Uncommitted.

## Module moves

- `share/codeteam_batch_fix_finding.py` → `lib/dan/integration/batch_fix_finding.py`
- `share/codeteam_batch_landed.py` → `lib/dan/integration/batch_landed.py`
- `share/codeteam_batch_send_back.py` → `lib/dan/integration/batch_send_back.py`
- `share/codeteam_batch_verdict.py` → `lib/dan/integration/batch_verdict.py`
- `share/codeteam_carried_check.py` → `lib/dan/integration/carried_check.py`
- `share/codeteam_carried_order.py` → `lib/dan/review/carried_order.py`
- `share/codeteam_checkout_notice.py` → `lib/dan/integration/checkout_notice.py`
- `share/codeteam_diff_plus_lines.py` → `lib/dan/integration/diff_plus_lines.py`
- `share/codeteam_failing_test_callees.py` → `lib/dan/integration/failing_test_callees.py`
- `share/codeteam_host_reservation.py` → `lib/dan/integration/host_reservation.py`
- `share/codeteam_interface_blast.py` → `lib/dan/integration/interface_blast.py`
- `share/codeteam_itest_lock.py` → `lib/dan/integration/itest_lock.py`
- `share/codeteam_keep_stage2_records.py` → `lib/dan/integration/keep_stage2_records.py`
- `share/codeteam_land_one.py` → `lib/dan/integration/land_one.py`
- `share/codeteam_loose_owned_tests.py` → `lib/dan/integration/loose_owned.py`
- `share/codeteam_merged_base.py` → `lib/dan/integration/merged_base.py`
- `share/codeteam_merged_landing.py` → `lib/dan/integration/merged_landing.py`
- `share/codeteam_moved_line.py` → `lib/dan/integration/moved_line.py`
- `share/codeteam_program_modules.py` → `lib/dan/integration/program_modules.py`
- `share/codeteam_queue_batch.py` → `lib/dan/integration/queue_batch.py`
- `share/codeteam_reaching_tests.py` → `lib/dan/integration/reach.py`
- `share/codeteam_recheck_at.py` → `lib/dan/integration/recheck_at.py`
- `share/codeteam_recheck_slow_report.py` → `lib/dan/integration/recheck_slow_report.py`
- `share/codeteam_refresh_lanes.py` → `lib/dan/integration/refresh_lanes.py`
- `share/codeteam_rit_roots.py` → `lib/dan/integration/rit_roots.py`
- `share/codeteam_rit_steps.py` → `lib/dan/integration/rit_steps.py`
- `share/codeteam_seed_zones.py` → `lib/dan/integration/seed_zones.py`
- `share/codeteam_serial_results.py` → `lib/dan/integration/serial_results.py`
- `share/codeteam_source_mtimes.py` → `lib/dan/integration/source_mtimes.py`
- `share/codeteam_term_handlers.py` → `lib/dan/adapters/term_handlers.py`
- `share/codeteam_unlanded_commits.py` → `lib/dan/integration/unlanded_commits.py`
- `share/codeteam_unscoped_reach.py` → `lib/dan/integration/unscoped_reach.py`
- `share/codeteam_warm_itest.py` → `lib/dan/integration/warm_itest.py`
- `share/codeteam_zone_steps.py` → `lib/dan/integration/zone_steps.py`
- `share/lane_branch_head.py` → `lib/dan/integration/lane_branch_head.py`
- `share/lane_cleanup_landing.py` → `lib/dan/integration/lane_cleanup_landing.py`
- `share/lane_entry_moved.py` → `lib/dan/integration/lane_entry_moved.py`
- `share/lane_entry_refused.py` → `lib/dan/integration/lane_entry_refused.py`
- `share/lane_hold_moved.py` → `lib/dan/integration/lane_hold_moved.py`
- `share/lane_hold_moved_owed.py` → `lib/dan/integration/lane_hold_moved_owed.py`

## Entry paths and composition

- `bin/buildq/slot/run_tool.py` → `bin/run_tool.py` (relative link)
- `bin/buildq/slot/xcodebuild_watch.py` → `bin/xcodebuild_watch.py` (relative link)
- `bin/buildq/watchdog/clear_incremental.py` → `bin/clear_incremental.py` (relative link)
- `bin/codeteam2` → `v2/codeteam2` (relative link)
- `bin/dan` → `lib/dan` (relative link)
- `scripts/dan` → `lib/dan` (relative link)
- `share/claude-hooks/agent-effort-guard.py` → `bin/hook-agent-effort-guard.py` (relative link)
- `share/claude-hooks/ccwuji-snapshot-run.py` → `bin/hook-ccwuji-snapshot-run.py` (relative link)
- `share/claude-hooks/effort-mode.py` → `bin/hook-effort-mode.py` (relative link)
- `share/claude-hooks/harness-guard.py` → `bin/hook-harness-guard.py` (relative link)
- `share/claude-hooks/provenance.py` → `bin/hook-provenance.py` (relative link)
- `share/claude-hooks/review-record.py` → `bin/hook-review-record.py` (relative link)
- `share/claude-hooks/shell-loop-guard.py` → `bin/hook-shell-loop-guard.py` (relative link)
- `share/claude-hooks/worktree-create.py` → `bin/hook-worktree-create.py` (relative link)
- `share/claude-hooks/worktree-remove.py` → `bin/hook-worktree-remove.py` (relative link)
- `share/claude-hooks/zone-guard.py` → `bin/hook-zone-guard.py` (relative link)
- `share/claude-hooks/capture-metrics.sh` inline Python → `bin/hook-capture-metrics.py`
- `share/claude-hooks/gate-push.sh` inline Python → `bin/hook-gate-push.py`. The shell keeps its standalone fallback when Python or the package cannot be reached.
- `lib/dan/program/warm.py` → `bin/worktree-warm`
- `lib/dan/program/zone.py` embedded child → `bin/zone-fallback`
- `lib/dan/zone/selection.py` and `lib/dan/program/kinds.py` pytest plugin string and import-path setup → `bin/zone-pytest` with a static plugin import
- `bin/codeteam-mail-forward` remote command quoting → `lib/dan/team/mail_route.py`
- `lib/dan/program/session.py` loop module lookup → explicit team, pane and plugin capabilities. Removed `scripts/interface/loop_loads.py` and resolved static imports in the interface reader.
- `lib/dan/program/landing_publication.py` module-cache replacement → normal queue import. `bin/codeteam-land` now imports the J6 package normally. Its existing bind remains in use until w9b lands.
- `lib/dan/contracts/conftest.py` discovers statically imported fixtures. The layer checker permits this file to import the contract program, with no direct adapter exemption.
- The historical notes from root, adapters and manifest CONDITIONS are now in each package’s MIGRATION.md. The guard specifications are in hooks/harness_guard/SPEC.md and hooks/zone_guard/SPEC.md.

## Removed path changes and dynamic bindings

Each source location below refers to the starting revision.

- `bin/buildq/slot/run_tool.py:5` &nbsp; `sys.path[:0] = [str(ROOT / "lib"), str(ROOT / "share"), str(ROOT / "bin")]`
- `bin/buildq/slot/xcodebuild_watch.py:5` &nbsp; `sys.path[:0] = [str(ROOT / "lib"), str(ROOT / "share"), str(ROOT / "bin")]`
- `bin/buildq/watchdog/clear_incremental.py:5` &nbsp; `sys.path[:0] = [str(ROOT / "lib"), str(ROOT / "share"), str(ROOT / "bin")]`
- `bin/codeteam:97` &nbsp; `sys.path.insert(0, str(TOOL_DIR / "lib"))`
- `bin/codeteam:106` &nbsp; `elif __name__ == "<run_path>":`
- `bin/codeteam-buildq:29` &nbsp; `sys.path[:0] = [str(ROOT / "lib"), str(ROOT / "share"), str(ROOT / "bin")]`
- `bin/codeteam-check-manifests:14` &nbsp; `sys.path.insert(0, str(HERE.parent / "lib"))`
- `bin/codeteam-check-team:17` &nbsp; `sys.path.insert(0, str(CT / "lib"))`
- `bin/codeteam-continue:28` &nbsp; `sys.path.insert(0, str(HOME / "v2"))`
- `bin/codeteam-continue:29` &nbsp; `sys.path.insert(0, str((HOME / "v2").resolve().parent / "lib"))`
- `bin/codeteam-land:13` &nbsp; `sys.path.insert(0, str(HERE.parent / "share"))`
- `bin/codeteam-land:14` &nbsp; `sys.path.insert(0, str(HERE.parent / "lib"))`
- `bin/codeteam-land:62` &nbsp; `_spec = importlib.util.spec_from_file_location("land_v55", HERE / "land_v55" / "__init__.py")`
- `bin/codeteam-land:64` &nbsp; `_spec.loader.exec_module(_land_v55)`
- `bin/codeteam-mail-forward:20` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))`
- `bin/codeteam-own:15` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))`
- `bin/codeteam-question:28` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))`
- `bin/codeteam-rt:16` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))`
- `bin/codeteam-slot:19` &nbsp; `sys.path[:0] = [str(ROOT / "lib"), str(ROOT / "share"), str(ROOT / "bin")]`
- `bin/codeteam-type-all:35` &nbsp; `sys.path.insert(0, str(HOME / "v2"))`
- `bin/codeteam-type-all:36` &nbsp; `sys.path.insert(0, str(HOME / "lib"))`
- `bin/codeteam-watchdog:19` &nbsp; `sys.path[:0] = [str((ROOT / "share").resolve().parent / "lib"), str(ROOT / "share"), str(ROOT / "bin")]`
- `bin/py-syntax-check:10` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))`
- `bin/swift-test-xcode:30` &nbsp; `sys.path[:0] = [str(ROOT / "lib"), str(ROOT / "share"), str(ROOT / "bin")]`
- `bin/watch-agent:46` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))`
- `bin/zone-tool:25` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "share"))`
- `bin/zone-tool:26` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))`
- `lib/dan/contracts/ccjin.py:7` &nbsp; `pytest_plugins = ["dan.contracts.program.ccjin"]`
- `lib/dan/contracts/clock.py:9` &nbsp; `pytest_plugins = ["dan.contracts.program.clock"]`
- `lib/dan/contracts/files.py:20` &nbsp; `pytest_plugins = ["dan.contracts.program.files"]`
- `lib/dan/contracts/git.py:6` &nbsp; `pytest_plugins = ["dan.contracts.program.git"]`
- `lib/dan/contracts/index_backup.py:5` &nbsp; `pytest_plugins = ["dan.contracts.program.index_backup"]`
- `lib/dan/contracts/launchd.py:10` &nbsp; `pytest_plugins = ["dan.contracts.program.launchd"]`
- `lib/dan/contracts/mailstore.py:10` &nbsp; `pytest_plugins = ["dan.contracts.program.mailstore"]`
- `lib/dan/contracts/net.py:7` &nbsp; `pytest_plugins = ["dan.contracts.program.net"]`
- `lib/dan/contracts/panes.py:8` &nbsp; `pytest_plugins = ["dan.contracts.program.panes"]`
- `lib/dan/contracts/patrol.py:7` &nbsp; `pytest_plugins = ["dan.contracts.program.patrol"]`
- `lib/dan/contracts/proc.py:9` &nbsp; `pytest_plugins = ["dan.contracts.program.proc"]`
- `lib/dan/contracts/program/patrol.py:38` &nbsp; `monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[4] / "v2"))`
- `lib/dan/contracts/program/team.py:69` &nbsp; `monkeypatch.syspath_prepend(str(tool / "v2"))`
- `lib/dan/contracts/program/zone.py:13` &nbsp; `monkeypatch.syspath_prepend(str(root / folder))`
- `lib/dan/contracts/session.py:9` &nbsp; `pytest_plugins = ["dan.contracts.program.session"]`
- `lib/dan/contracts/team.py:11` &nbsp; `pytest_plugins = ["dan.contracts.program.team"]`
- `lib/dan/contracts/tool_command.py:5` &nbsp; `pytest_plugins = ["dan.contracts.program.tool_command"]`
- `lib/dan/contracts/wuji.py:8` &nbsp; `pytest_plugins = ["dan.contracts.program.wuji"]`
- `lib/dan/contracts/zone.py:4` &nbsp; `pytest_plugins = ["dan.contracts.program.zone"]`
- `lib/dan/program/hooks.py:64` &nbsp; `sys.path.append(str(root / "share"))`
- `lib/dan/program/landing_publication.py:143` &nbsp; `previous = sys.modules.pop("docs_queue", missing)`
- `lib/dan/program/landing_publication.py:144` &nbsp; `sys.path.insert(0, folder)`
- `lib/dan/program/landing_publication.py:150` &nbsp; `sys.path.remove(folder)`
- `lib/dan/program/landing_publication.py:152` &nbsp; `sys.modules.pop("docs_queue", None)`
- `lib/dan/program/session.py:32` &nbsp; `def loop_module(name):`
- `lib/dan/program/session.py:35` &nbsp; `sys.path.insert(0, v2)`
- `lib/dan/program/session.py:77` &nbsp; `sys.path.insert(0, str(directory))`
- `lib/dan/program/warm.py:5` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parents[2]))`
- `lib/dan/program/zone.py:20` &nbsp; `sys.path[:0] = [root + '/lib', root + '/share']`
- `lib/dan/program/zone.py:29` &nbsp; `sys.path.append(str(ROOT / "share"))`
- `lib/dan/runtime/init/provision.py:43` &nbsp; `register = ports.loop_module("plugin_ports").register`
- `lib/dan/runtime/scripts.py:182` &nbsp; `self.ports.loop_module("program").open_team(t.manifest)`
- `lib/dan/runtime/seats.py:29` &nbsp; `return self.ports.loop_module("herdr").Herdr(herdr_session)`
- `lib/dan/testsel/kinds.py:42` &nbsp; `PLUGIN = "dan.program.kinds"`
- `scripts/interface/__init__.py:5` &nbsp; `sys.path.append(str(Path(__file__).resolve().parents[2] / "lib"))`
- `scripts/interface_check.py:12` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parent))`
- `scripts/interface_check.py:13` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))`
- `scripts/interface_extract.py:11` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parent))`
- `scripts/interface_extract.py:12` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))`
- `scripts/owners_check.py:11` &nbsp; `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))`
- `share/claude-hooks/agent-effort-guard.py:5` &nbsp; `sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))`
- `share/claude-hooks/capture-metrics.sh:5` &nbsp; `sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(sys.argv[1])), "../../lib")))`
- `share/claude-hooks/ccwuji-snapshot-run.py:5` &nbsp; `sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))`
- `share/claude-hooks/effort-mode.py:5` &nbsp; `sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))`
- `share/claude-hooks/gate-push.sh:40` &nbsp; `sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(sys.argv[1])), "../../lib"))`
- `share/claude-hooks/harness-guard.py:5` &nbsp; `sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))`
- `share/claude-hooks/provenance.py:5` &nbsp; `sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))`
- `share/claude-hooks/review-record.py:5` &nbsp; `sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))`
- `share/claude-hooks/shell-loop-guard.py:5` &nbsp; `sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))`
- `share/claude-hooks/worktree-create.py:5` &nbsp; `sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))`
- `share/claude-hooks/worktree-remove.py:5` &nbsp; `sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))`
- `share/claude-hooks/zone-guard.py:5` &nbsp; `sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))`

## Duplicate bodies consolidated

The starting-revision groups below give the original modules, line numbers and function names.

- `dan.fakes.launchd:47.reinstall` · `dan.adapters.launchd:83.reinstall`
- `dan.buildq.num:4.num` · `dan.deck.collect._conf_num:5._conf_num`
- `dan.hooks.words.segments:84._escaped` · `dan.hooks.words.command_newlines:54._escaped`
- `dan.program.hooks:27.git` · `buildq.slot.wiring:43.git`
- `dan.deck.collect.read_savings:42._tokens` · `dan.deck.collect._int:4._int`
- `dan.runtime.storage:8.is_file` · `dan.team.entries:28.regular`
- `dan.testing.landing_folders:11.refuse` · `dan.testing.validation:25.refuse`
- `dan.screen.exit_dialog:10._bare` · `dan.screen.permission_prompt:16._bare`
- `dan.fakes.net:20.get` · `dan.adapters.net:13.get`
- `dan.fakes.net:17.post` · `dan.adapters.net:10.post`
- `dan.paths.landing:6.receipt_path` · `dan.wujiflow.receipts:10._receipt`
- `dan.contracts.program.ccjin:61.project` · `dan.contracts.program.ccjin:66.receipts`
- `dan.testing.scheduler_team:41.save_state` · `dan.testing.scheduler_team:47._write_state`
- `dan.fakes.ccjin:168.prove` · `dan.adapters.ccjin:100.prove`
- `dan.testing.scheduler_team:32.sessions` · `dan.testing.stagger:49.sessions`
- `dan.testing.scheduler_team:35.load_state` · `dan.testing.scheduler_team:38._read_state`
- `dan.zone.check_could_not_run:7.__bool__` · `dan.testing.scheduler_team:56.held` · `dan.testing.stagger:43.halted` · `dan.testing.stagger:46.held` · `dan.testing.commands:68.is_user` · `dan.hooks.zone_guard.stdin_file:13.__bool__`
- `dan.testing.scheduler_panes:83.agent_rename` · `dan.testing.scheduler_panes:101.pane_rename`

Additional shared code includes the interpreter check in dan.program.interpreter and the moved-branch reason in dan.review.changes.

## Import cycles removed

The runtime consumes the session protocol from dan.ports.session. Hook recursion uses the event session’s command, ref-move and target callbacks. The runner-input token belongs to check_command_word.

- `dan.runtime.session` → `dan.runtime.git` → `dan.runtime.idle` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.guides` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.roles_landing` → `dan.runtime.promotion` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.init.plan` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.init.create` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.init.provision` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.doors.checks` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.doors.features` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.doors.squash` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.doors.ready` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.doors.integration` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.doors.accept` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.doors.push` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.api_resume.branch_sweep` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.api_resume.branches` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.api_resume.resume` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.api_resume.removal` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.api_resume.builds` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.api_resume.cleanup` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.api_resume.accepted` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.api_resume.sweep` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.api_resume.requests` → `dan.runtime.session`
- `dan.runtime.session` → `dan.runtime.api_resume.wake` → `dan.runtime.idle` → `dan.runtime.session`
- `dan.hooks.zone_guard.check_program` → `dan.hooks.zone_guard.check_command` → `dan.hooks.zone_guard.awk_program` → `dan.hooks.zone_guard.inner_git` → `dan.hooks.zone_guard.check_command_word` → `dan.hooks.zone_guard.check_tool` → `dan.hooks.zone_guard.check_program`
- `dan.hooks.harness_guard.line_target` → `dan.hooks.harness_guard.part_target` → `dan.hooks.harness_guard.bash_target` → `dan.hooks.harness_guard.inner_target` → `dan.hooks.harness_guard.line_target`
- `dan.hooks.harness_guard.bash_target` → `dan.hooks.harness_guard.inner_target` → `dan.hooks.harness_guard.bash_target`
- `dan.hooks.zone_guard.inner_git` → `dan.hooks.zone_guard.check_command_word` → `dan.hooks.zone_guard.placeholder_program` → `dan.hooks.zone_guard.inner_git`
- `dan.hooks.zone_guard.judge_unquoted_substitutions` → `dan.hooks.zone_guard.judge_segments` → `dan.hooks.zone_guard.check_command` → `dan.hooks.zone_guard.awk_program` → `dan.hooks.zone_guard.inner_git` → `dan.hooks.zone_guard.judge_unquoted_substitutions`
- `dan.hooks.zone_guard.check_command` → `dan.hooks.zone_guard.judge_substitutions` → `dan.hooks.zone_guard.check_command`
- `dan.hooks.zone_guard.zone_ref_subcommand` → `dan.hooks.zone_guard.zone_ref_move` → `dan.hooks.zone_guard.zone_ref_subcommand`
- `dan.hooks.zone_guard.zone_ref_subcommand` → `dan.hooks.zone_guard.zone_ref_for_each_repo` → `dan.hooks.zone_guard.zone_ref_runs` → `dan.hooks.zone_guard.zone_ref_move` → `dan.hooks.zone_guard.zone_ref_subcommand`
- `dan.hooks.zone_guard.zone_ref_runs` → `dan.hooks.zone_guard.zone_ref_move` → `dan.hooks.zone_guard.zone_ref_for_each_repo` → `dan.hooks.zone_guard.zone_ref_runs`

## Checks

The final AST scan covered 1,464 modules and 4,188 concrete bodies, excluding symlink aliases and the other workers’ files. No duplicate bodies, cycles or executable loader calls were found. The sole `host` attribute read is `host.lower()` on an HTTP Host string in deck/server/host_allowed.py.

The temporary Git index supplies the proposed file names to the inventory scripts. Both scripts read contents from the worktree. Interface extraction and verification used isolated empty team and launchd directories plus the repository’s manifests, zone.mk and plists. The real index was left alone.

The focused run passed 529 tests. Eight screen tests passed in a separate invocation to isolate the test directories’ conflicting conftest imports. See suite, screen, owners and verify in this folder.

## Program results

One invocation of `tests/program` on the unmodified test tree took 76.23 seconds. All 90 entry-point golden cases passed. The directory as a whole had 157 passes and 17 failures. Fourteen use runpy on a script in a child interpreter with no checkout import root. Two use SourceFileLoader, including one that puts a decoy package first. One imports the removed loop lookup reader. The failures occur at import time, before any subsequent behavior assertions. Those assertions still need coverage in w9e's replacements.

- `test_g4_replay_and_commit`
- `test_join_paused_output`
- `test_landing_team_contract`
- `test_land_history_names`
- `test_land_namespace`
- `test_imports_launchd_from_own_checkout`
- `test_land_loop_modules`
- `test_session_exports[codeteam-check-team]`
- `test_session_exports[codeteam-check-manifests]`
- `test_session_exports[codeteam-continue]`
- `test_session_exports[codeteam]`
- `test_session_exports[codeteam-own]`
- `test_session_exports[codeteam-question]`
- `test_session_exports[codeteam-rt]`
- `test_session_exports[codeteam-type-all]`
- `test_session_exports[watch-agent]`
- `test_session_process_options`

## Test inventory

- The 14 new tests under `lib/dan/integration/tests` exercise holds, checkout notification, batch races, retention, warming and timestamp copying, reach and selection, Jin command construction, manifest synchronization and restart inputs.
- New shared contracts cover file and link timestamps, kind selection and implicit receipt selection. The HTTP handler exercises urllib in memory. Patrol supplies its session with FakeProc.
- The layer allowlist is empty. All 55 scoped packages have CONDITIONS.md and 1,550 test references resolve by file and definition. The 917 lines naming files owned by w9e are listed in `w9e-conditions.txt`. A matching definition does not establish that the test has survived the other branch’s rebuild.
- The `owners` log contains the 154 remaining out-of-scope omissions, unchanged from the starting revision. No files have two owners, and all proposed files in lib, bin, share and v2 are owned.
