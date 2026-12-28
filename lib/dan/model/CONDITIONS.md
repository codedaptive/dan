- Manifest and JSON record types retain their dictionary representation — tests/unit/test_dan_model.py::test_record_shapes
- A session carries its seat identity and launch directory — tests/unit/test_dan_model.py::test_seat
- Each transcript scan owns its collections — tests/unit/test_dan_model.py::test_independent_scans
- Lock, squash and commit files retain distinct prefixes — tests/unit/test_dan_model.py::test_state_names
- Scheduler and patrol agree on ready states and start grace — tests/unit/test_dan_model.py::test_scheduler_values
- History results stay frozen and preserve optional result defaults — tests/unit/test_dan_model.py::test_history_results
- History errors retain the Wuji answer or the refused base positions — tests/unit/test_dan_model.py::test_history_refusal
- Session and guard errors carry their codes and refusal details — tests/unit/test_dan_model.py::test_session_errors
- `CodexLaunchRefused(reason, detail='')`, a ValueError whose message is '<reason>: <detail>' (or just reason), with .reason and .detail; raised by dan.manifest.check_codex_launch and dan.paths.codex_home.
- A carried order holds its name, unlanded commits and cut time — tests/unit/test_codeteam_carried_order.py::test_a_record_gives_its_name_unlanded_commits_and_cut_time
- The queue client reports the runner start failure — tests/buildq/runner/integration/test_slot_start_runner.py::test_ensure_runner_raises_start_failure
- A stalled job write carries the affected ticket — tests/unit/test_dan_model.py::test_stalled_ticket
- A check that could not run has its own refusal type — tests/zone/unit/test_zone_tool_run_check.py::test_could_not_run_values
- Join, squash and trial merge results are immutable and compare by value — tests/unit/test_dan_model.py::test_result_dataclasses_are_frozen_and_equal
- Build queue settings default to six landing jobs — tests/unit/test_dan_model.py::test_queue_settings
- A successful launch job reinstall needs no reason and the result is immutable — zone/tests/test_launchd.py::test_result_is_frozen_and_success_reason_defaults_to_none
- SESSION_PREFIX (CODETEAM_) is the data-layer home of the session env prefix, built from env_name — tests/unit/test_dan_model_session_prefix.py::test_session_prefix
- without_credentials(remote) shows a remote with no password or token: a URL (scheme characters before ://) drops everything up to its last @ and then from its first ? or #; with no @, an authority holding two or more colons after any IPv6 bracket, or a port that is not all digits, drops the host and everything after it (https://user:pw:12 gives https://), while a single all-digit port stays (https://user:12345); the schemes ssh, git, http, https, ftp, ftps, file, git+ssh and ssh+git (any case) keep their scheme, and any other scheme, one not led by a letter included, prints no scheme, only the location past its last @ with no query or fragment; ssh:// with a single @ and scp keep a lone plain user and drop a password; a remote with no scheme that is local by git rule (no colon, or a slash before the first) drops everything up to its last @ and from its first ? or #, and plain names pass through — tests/unit/test_dan_model_without_credentials.py::test_without_credentials
- text_without_credentials(text) rewrites every URL and every remote holding an @ in free text through without_credentials, drops from the first ? or # of every word whose path starts with /, ./, ../ or ~/ (at the word start or after : ( [ { =), keeps every byte outside the dropped userinfo and leaves trailing punctuation outside the URL; in a URL with a scheme everything from // to the last @ is dropped wherever that @ sits, across whitespace and later URL starts, so text between a clean URL and a later URL's @ is dropped too (SPEC v5.5 s25 step 3); a word opens a password when it holds a user, a colon and at least one byte after the colon; when no @ follows it before the next URL start, it opens none if both the user and the password begin with /, ./, ../ or ~/ (so /home/x:/bin and a PATH list followed only by a URL open none, while ./user:pw and /user:pw do), and when an @ follows, the user opens whatever its password begins with and the whole word drops (failed ./user:/pw x@h here gives failed h here); a URL ends at whitespace or the next URL start, and only its own userinfo, up to its last @, is dropped; text between URLs is kept and scrubbed as free text; a head with a colon and no @, a path word (read to whitespace, past its leading slashes) that opens a password, or a bare head with no slash opens a password, which runs across whitespace to the last @ before the next URL start; with no @ there but one later in the text, the opening word and its password are dropped up to the whitespace before that start; with no @ after it at all, the URL ends at its word (an all-digit port stays); a password opened by a free word before a URL start runs to the last @ before the URL start after the one it precedes, and with no @ there but one later in the text, the word and its password are dropped up to the URL it precedes, which is kept; a password with no @ after it still opens in two places only: a URL's first path segment (counted after leading ./, ../, ~/ and empty // segments, ending at /, ? or #) whose user side, when it holds an @, has no , ; or | before its last @, and otherwise has no . / or @, with no @ from its colon to the next URL start, its password running from the colon and dropped up to whitespace or the next URL start, whichever comes first, with trailing . , ) ; kept (failed https://h/user@mail.example.com:pw here gives failed https://h/ here); and a free word directly before a URL, or stuck to it or to an opening mark ( " ' ` < [ { before it (those marks are kept), or ending in a run of those marks followed by whitespace before the URL (that run drops with the word: failed user:pw( https://h/x here gives failed https://h/x here), whose user side, when it holds an @, opens unless its password run (trailing . , ) ; and opening marks stripped) holds / or ., and otherwise has no . / or @, whose colon is not a scheme's ://, and with no @ after its colon in the text, dropped whole (failed a@b:pw https://h/x here gives failed https://h/x here; failed git@host:o/r.git https://h/x here is kept); in both, a run after the colon made only of digits and colons, with trailing . , ) ; stripped (and in the free word, trailing opening marks too), is kept; deeper path segments, query values, ports, times such as 12:30:05 and every other colon word in prose are kept; a piece joined after a URL by , ; | or ) is scrubbed with that URL as one word, with no kept user; a label: before a quoted remote is scrubbed with the remote, unless the quote closes right after the remote; a word whose last @ ends it is a remote; X@{...} keeps X only when the brace holds an integer, a negative integer, or upstream, u or push (git reflog), and any other X before @{ is dropped; known residues, kept by ruling: a spaced password in a first segment prints its words after the first space; a slash-led file:line or port word before an @ is dropped with it (see /tmp/a.log:12 x@h here gives see h here); a prose word after the last @ with no URL after it prints (failed x@h user:pw here); a , ; or | before the @ in a first segment keeps it, and the URL rewrite then prints from that @ (https://h/r,us@er:pw here gives https://er:pw here); an scp remote whose path holds no / or . before a URL drops (failed git@host:repo https://h/x here gives failed https://h/x here) — tests/unit/test_dan_model_text_without_credentials.py::test_text_without_credentials
- url_starts(text) gives the index of each URL in a text: the first letter or digit of the whole run of scheme characters before each ://; a :// whose run follows _, / or : and whose word holds an @ is not a URL start — tests/unit/test_dan_model_text_without_credentials.py::test_text_without_credentials
- patrol BRANCHES lines come from plain values: heads, backup-mirror and legacy-lane groups in that order, six names at most each, remote names printed without credentials, the integration branch left out except when unmirrored; branch_groups returns (local, heads, unmirrored, backup, legacy) and holds BACKUP_PREFIX; branch_lines names the heads remote through without_credentials, origin when unset; with heads_remote none the heads line counts the branches here only, names no remote, and leaves any heads entries out — tests/unit/test_dan_model_branch_lines.py::test_branch_lines When mirror_remote is exactly none, the backup-mirror group prints no line; a set remote is printed without credentials; an unset one prints the backup mirror. branch_lines(..., mirror_on=None) takes the mirror-off answer from mirror_on when given, else from dan.manifest.mirror_on({"mirror_remote": mirror_remote}); with the mirror off there is no backup-mirror line and the HELD ON PURPOSE (branches) line names no place ("N finished work-order backups kept as recovery copies: ..."); with it on, the HELD line names the mirror without credentials, the backup mirror when unset - tests/unit/test_dan_model_branch_lines.py::test_branch_lines
- patrol_text(heads_remote, mirror_on=False, mirror_min=60) returns TEXT with its heads-remote token replaced by the heads remote without credentials (origin when unset; "here" only for none): with mirror_on, the BRANCHES clause says live work's are copied hourly to refs/backup/* at mirror_min 60, every <n> minutes at any other positive mirror_min, and with no scheduled push at mirror_min <= 0; without mirror_on it drops the clause, ending at the finished-branches clause and ". Lines: " — tests/unit/test_dan_model_patrol.py::test_patrol_text
- JobClaim(pid, host, time) is the record a job's claim marker holds; format gives one sorted-key JSON line, parse gives the claim back, or None for empty text (a marker read between its create and its write) or text that is not a claim — tests/unit/test_dan_model_job_claim.py::test_job_claim
- lock_holder_pid(text) gives the integer pid of a lock file's JSON object; anything else gives None (bad JSON, nesting too deep, not an object, pid not exactly an int) — lib/dan/tests/test_model_lock_holder_pid.py::test_lock_holder_pid
- FaultRecord.id is optional (default None), outside equality and repr; it tells apart lines that are otherwise identical.

## clock

- Bounded durations reject negative sleep, nonfinite and out-of-range values — lib/dan/contracts/test_clock.py::test_invalid_sleep

## files

- File metadata exposes byte size and nanosecond and second times — lib/dan/contracts/test_files.py::test_append_and_info, lib/dan/contracts/test_files.py::test_file_info_wall_seconds
- Text conversion preserves binary records and distinguishes decoding policies — lib/dan/contracts/test_files.py::test_text_and_bytes
- Invalid byte offsets report EINVAL — lib/dan/contracts/test_files.py::test_byte_window
- Encoding a malformed record cannot replace a valid one — lib/dan/contracts/test_files.py::test_failed_write

## proc

- Exit fields distinguish codes, signals and an unknown result after adoption — tests/buildq/runner/integration/test_buildq_job_exit.py::test_reconcile_job_exit
- Process exits retain raw streams and failures distinguish deadlines from start errors — lib/dan/contracts/test_proc.py::test_run, lib/dan/contracts/test_proc.py::test_failures
- ProcessError carries pid (int | None, keyword-only, default None); LocalProc.run sets it to the child's pid only when the child survives SIGKILL; every other ProcessError has pid None

## git

- Git entries, commits, changes and linked checkouts retain their object identities — lib/dan/contracts/test_git.py::test_objects, lib/dan/contracts/test_git.py::test_history, lib/dan/contracts/test_git.py::test_diff, lib/dan/contracts/test_git.py::test_worktrees

## wuji

- A Wuji record is immutable and compares by value — tests/unit/test_dan_paths_wuji_record.py::test_wuji_record_model
- Wuji refusals retain the parsed answer and its typed outcome — lib/dan/contracts/test_wuji.py::test_origin_moved
- The supported Wuji version excludes obsolete and unreadable releases — lib/dan/tests/test_wuji.py::test_version_floor
- Until the flip, NEW_STORED.session is codeteam and NEW_STORED.warm_lock is codeteam-warm.lock, the names the writers use — lib/dan/tests/test_names_table.py::test_stored_names

## ccjin

- A Jin proof contains per-test outcome, timing, reuse, dispute and result identity — lib/dan/contracts/test_ccjin.py::test_proof
- A broken Jin transport is distinct from a returned failing verdict — lib/dan/contracts/test_ccjin.py::test_transport_error

## panes

- A missing terminal target carries a tmux diagnostic — lib/dan/contracts/test_panes.py::test_tmux_windows

## mailstore

- Drop outcomes distinguish missing, delivered and already dropped messages — lib/dan/contracts/test_mailstore.py::test_drop
- Persisted mail flags combine across delivery attempts — lib/dan/contracts/test_mailstore.py::test_mark_guard

## launchd

- Job labels and programs identify old copies independent of filename — lib/dan/contracts/test_launchd.py::test_installed_plists
- Distinct UTF-8 session names retain distinct job labels — lib/dan/tests/test_jobs.py::test_server_labels
- A failed service installation reports the label and reason — tests/buildq/watchdog/integration/test_watchdog_install.py::test_launchd_arguments_and_error

## buildq

- The wait notice precedes cached answers at the configured interval — tests/zone/unit/test_single_wait.py::test_wait_for_lock_repeats_at_each_interval_until_taken

- Tool lookup reports a missing executable outside wrappers — tests/buildq/scenarios/integration/test_slot_queue.py::test_no_wrapper_recursion
- job_child_env(job, runner_env) returns a new copy of job["env"] with each name in job["env_dropped"] set from runner_env when present, and the dropped names runner_env lacks, sorted; it never changes job — tests/unit/test_dan_model_job_child_env.py::test_job_child_env

## net

- A network error retains the HTTP status — lib/dan/contracts/test_net.py::test_http_error

## team

- A team view supplies report settings and seat list IDs — v2/tests/test_list_reports.py::test_reports
- Launch configuration groups flags, settings, exports and paths — lib/dan/contracts/test_team.py::test_session_inputs
- Seat data separates managed staff and live launch targets — lib/dan/contracts/test_team.py::test_session_inputs
- Team settings capture the opening machine values — lib/dan/contracts/test_team.py::test_session_machine
- Patrol instructions and wake tokens agree on which lead findings wake the orchestrator — v2/tests/test_patrol_text.py::test_patrol_text_finding_routing_tokens
- Waiting stages apply equally to landing and nonlanding teams — v2/tests/test_lane_lines.py::test_lane_lines_skips_nonlanding_waits
- A lane uses only the selected transcript to classify its leads and parks a dead lead without a tree after a day — lib/dan/contracts/test_patrol.py::test_lane_states_follow_transcript

## Scheduler

- The mirror settings preserve the branch selection of each manifest — v2/tests/test_backup_v55.py::test_backup_v55_selection
- Label prefixes enumerate current and legacy runner families — tests/unit/test_codeteam_runner_jobs.py::test_launchd_label_constants

## harness

- A model's family is openai, anthropic, neon, helium or unknown, ignoring case and an effort suffix — tests/unit/test_dan_model_harness_resolve.py::test_family_of
- The final selection follows the last setting that names each field, and the rules are checked only on that final selection. With no manifest list, a model outside openai, neon and helium runs only in Claude Code. A manifest narrows but never widens, and a missing harness is refused with no substitute — tests/unit/test_dan_model_harness_resolve.py::test_resolve
- A fallback switches harness and keeps the model. It uses Claude Code only unless the manifest names others, and stops when none are left — tests/unit/test_dan_model_harness_resolve.py::test_fallback
- Neon and Helium delegate only to Neon or Helium in agy. A helper on another vendor's or an unknown vendor's model, or on another harness, runs as a peer seat — tests/unit/test_dan_model_harness_resolve.py::test_delegate
- worktree_team(worktree) returns the first path part that starts with team-, or None; it imports under Apple's /usr/bin/python3 3.9 — lib/dan/integration/tests/test_fault_log_py39.py::test_fault_log_python39
