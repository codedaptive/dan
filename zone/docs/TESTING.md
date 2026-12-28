# TESTING

Tests run through `make zone-test-one DIR=<folder>` (one folder or file, recorded) and `make zone-test` (the zone
suite, recorded); `make zone-test-status` reads the records. In a repo with no root Makefile, codeteam's zone.mk
supplies `test-one`, which finds the Python and shell tests described below; `DIR=.` means each path in the lane's
`CODETEAM_OWNS`; an owned file runs only if it is a test by name, an owned pytest file or folder under a folder named
another group than the run's (`unit`, `integration` or `validation`) is skipped with that group, an owned folder
under no such folder gets `--ignore` for each folder below it that starts another group's tests (the legs below),
with or without `CODETEAM_KINDS_BY_NAME=1`, and with `CODETEAM_OWNS` empty `DIR=.` is refused.
When `zone-tool test-one` plans the run, use `make zone-test-one DIR=<package> SWIFT_TEST_ARGS="--filter Suite"`
for a named Swift suite. Each unit or integration target declaring it runs that suite alone. A miss exits 6
from `zone-tool`. A repo Makefile running its own `test-one` decides what it runs. A DIR outside every package that holds only
placeholder files (`.gitkeep`, `.keep`, `.DS_Store`) runs no `test-one` at all: its record is NO TESTS, exit 0.
A planned pytest file whose tests a `-k` or `-m` filter in `PYTEST_ARGS` deselected to none is not no tests:
`test-one` prints `FAIL <files> (exit <rc>, ran no test, <s> s)` and exits 6 (2 under make), and the record is FAIL,
exit 1, reason `ran no test: <files>`.
With zone.mk's `test-one`, run a group with `CODETEAM_TEST_GROUP=integration make zone-test-one DIR=<path>`; the group
reaches the tests through the build queue and `test-one`. Non-unit groups have separate records; unset and `unit` share one,
except a folder DIR under the repo's top-level `tests/` named `integration` or `validation` (or under one), which unset runs
in that group and records it.
With `CODETEAM_KINDS_BY_NAME=1` (separate records), `test-one` runs only the tests named the group: under a folder
named `unit`, `integration` or `validation`. An unnamed test runs only in the unit run, unless its own markers keep
it out of a unit run (pytest) or it reads `$CODETEAM_TEST_GROUP` or `$GROUP` (shell). A pytest file under another kind's
folder does not run, nor does a `.sh` whose `shell_test_kind` is another kind (one that reads the group runs in every
group, though on a team without Jin a `.sh` or `.py` file given as DIR under an `integration` or `validation` folder takes
that folder's group, and a different group set on it is refused; but `make zone-test-one DIR=<that .py or .sh file>` with zone.mk's own test-one runs it as its kind, `CODETEAM_TEST_GROUP=<kind>`, and is refused with `CODETEAM_TEST_GROUP` on make's command line), nor a script or `.sh` directly in a repo test folder of another kind unless it is given as DIR (the run lists
each in a `skipped N test file(s) in <folder>` line), and a folder
below DIR that starts another kind's tests gets `--ignore`, so pytest never collects it; `INTERFACE.md` (zone.mk) has
the legs a non-unit run splits into.
Every pytest command `test-one` runs carries `--durations=0 --durations-min=0 --rootdir=.`; the record's `file_seconds` gives
each test file's seconds and `test_seconds` each test's (pytest node id), and those durations lines go to the record's
`.log` only.
The record key includes `SWIFT_TEST_ARGS`, `CARGO_TEST_ARGS`, `PYTEST_ARGS` and `PYTEST_ADDOPTS`, and a `cmd=` word when `ZONE_TEST_ONE_CMD` is not the default; see
`INTERFACE.md` for collision limits and which arguments reach the tests.
A `PYTEST_ARGS` that names pytest files runs only those files, one pytest process per folder's files as planned files
run, in the run's group; a named file of another group is refused (exit 2). `INTERFACE.md` has the
details.

Both targets go through the build queue (`zone/docs/build-queue.md`): the run is a job the runner starts when its class
has a share free, and make waits `ZONE_JOB_WAIT` seconds for it (default `auto`: the session's shell limit minus a minute,
1740 s where `BASH_DEFAULT_TIMEOUT_MS` is 1800000, else 100 s; `INTERFACE.md` has the rule). A
job still queued or running then makes the recipe fail with zone-tool's exit 4 (make reports "Error 4") and print, as its last line,
`WAITING: zone-tool job wait <ticket>`. That is not a test failure: run that one line (`zone-tool job wait <ticket>`, which
blocks for the same shell limit less a minute; exit 0 and the record when done, 4 and the same line while waiting) until it answers. `ZONE_JOB_WAIT=0`
waits until the job is done (gates and scripts); `CLASS=full|post|pre|dev` picks the class (`zone-test-one` defaults to
`dev`, `zone-test` to `full`). A repeat on unchanged code is answered from its record without queueing. Make succeeds for a
PASS and fails ("Error 1") for a test that ran and failed. If the queue is unavailable, the test runs in the foreground and stderr says so.

Queue tests in `tests/zone/unit/` and `tests/zone/integration/` use a fake clock, process table and checkout. Makefile tests in `tests/zone/validation/` use isolated scratch queues. `zone/tests/test_hang_rule.py` checks the hang window, output, strict CPU threshold, unknown samples,
short-lived workers, settings, CPU-time parsing, tree exclusions and the wait loop with fake processes, clocks and
CPU readers; it makes no real waits. `tests/zone/integration/test_commit_record.py` checks clean-commit unit proof, dirty tracked
and untracked files, failed results, per-key newest results, group filtering and cached answers at a new commit;
these unit cases use a fake checkout, processes and clock (v52-zone Ruling 1).
Its table `test_sparse_commit_evidence` models a sparse checkout with the Git fake (sparse to `src/`, a ccwuji manifest, untracked `cargo-target/` output): a passing run is logged as unit evidence at git HEAD, unchanged by the run; an edit inside the sparse paths is not logged. Rows with a tracked `.test-record*` file, at the root or in a subfolder of the sparse paths, show that the file's change does not make the run unclean, while an edit to a tracked source file beside it still does.
`tests/zone/integration/test_request_commit.py` checks request cleanliness with fake Git and Wuji.
`tests/zone/integration/test_widen_record.py` checks a temporary widening and narrowing in a scratch Wuji request.
`tests/zone/validation/test_ccjin_package_cover_real.py` runs a `covers = "package"` check through `zone-tool job submit` in a real ccwuji request folder whose paths leave out a path-dependency crate. The one-run widen brings the crate in, the check is proven, and the folder's `git sparse-checkout list` is the same afterwards.
`bin/buildq/runner/tests/test_buildq_hang.py` checks the run-job backstop's doubled window, busy CPU, log growth, unknown samples,
fresh watches after restart, slot jobs never being killed and spawn not adding a time limit, using fake CPU samples
and signals with no real clock waits.
`zone/tests/test_launchd.py` checks the bootout wait's counts and sleeps, the one bootstrap retry, the combined
reinstall's order and reasons (a `LABEL_PREFIX` label retires its `OLD_LABEL_PREFIX` copy before the bootstrap,
installs nothing while that copy stays loaded, and an `OLD_LABEL_PREFIX` label has no retire step),
`retire_old_label`'s bootout, plist removal and verdict (with the new label's plist left alone, and a label not under `LABEL_PREFIX` refused with ValueError),
`old_label`'s swap and its ValueError for a label not under `LABEL_PREFIX` and a dot, `old_job_installed`'s plist by
file name or by Label, and its absence, `old_job_present`'s plist answer (no launchctl run), loaded-only answer and
absent answer (one `launchctl print`), and the ValueError of both, the exact launchctl
arguments (no timeout), and that import starts no
process, through a fake launchctl and sleep; it runs no launchctl and no real sleep.
`bin/buildq/runner/tests/test_buildq_team_slot.py` is a pytest unit test of the runner's team guarantee (who starts, over the budget
and ceilings, the holds it obeys, `guarantee: "team"` in the first running write) and of the quick lane (cargo slot jobs
and run jobs by recorded wall time, the limit of 4, oldest first, the shared pool not counting quick jobs) and the
heartbeat's `teams`, with job
dicts and a stubbed spawn; `tests/zone/unit/test_zone_tool_job_line.py` checks `job status`'s ` guarantee=` suffix. The share
modules it uses have their own unit tests in `tests/unit/` (`test_codeteam_job_team.py`, `test_codeteam_team_slot.py`,
`test_codeteam_team_counts.py`, `test_codeteam_startable.py`, `test_codeteam_class_pick.py`,
`test_codeteam_pool_admits.py`).
A settled job's empty `env` (D560): `tests/unit/test_codeteam_settled_env.py` (`settled_env`), `tests/unit/test_codeteam_clean_settled_env.py`
(`clean_settled_env` on a scratch folder), `bin/buildq/runner/tests/test_buildq_settled_env.py` (`Runner.settle` and the runner's startup clean) and
`tests/zone/integration/test_zone_tool_settled_env.py` (`update_job` settles, an integration test) are pytest tests.
`tests/zone/integration/test_zone_tool_buildq_launch.py` is an integration test (zit) of zone-tool's
`start_runner` that writes launchd plists through the files fake and checks its exact kickstart command: the label from
the first plist (name order) running the checkout's `bin/codeteam-buildq` on the queue, the no-job reason (no plist,
another program, another queue), the override, and the not-loaded and other-failure messages;
`bin/buildq/runner/tests/test_slot_start_runner.py` covers `codeteam-slot`'s. Tests that start scratch
runners set `CODETEAM_BUILDQ_LAUNCH` to `zone/tests/fake-launchctl`, which receives the kickstart arguments and starts
`$CODETEAM_BUILDQ` in the background (default `<repo>/bin/codeteam-buildq`), or exits 113 with `Could not find service`
when it is not executable. Nothing on the queue path (the runner, `zone-tool job`, `codeteam-slot`) calls `tmutil`: every test that runs the runner, `zone-tool` or `codeteam-slot` puts a stub `tmutil` first on the
PATH it gives them, as a guard, so no test can reach the real one.
`buildq-sched.sh` (order, budget, the team guarantee and the heartbeat's `teams`, cost, load, swap, warm lock, the `hold` field, modes, a malformed config or job file,
`env` kept while queued or running and `{}` once settled (D560), a too-big number in queue.toml, a child that leaves no fresh record or answers from a record,
fifty finished files), `buildq-restart.sh` (19 checks across nine scenarios: a dead runner, adopted and broken jobs,
slot liveness, pruning, adopted jobs answered from a record and `env` kept while queued or running and `{}` once settled), `bin/buildq/runner/tests/test_buildq_install.py` (the launchd
file), `buildq-e2e.sh` (the real runner with `zone-tool job` and `codeteam-slot`), `tests/zone/integration/test_queue_commands.py`, `tests/zone/integration/test_queue_fallback.py` and `tests/zone/validation/test_make_job.py`
(the verbs and the make targets), `slot-queue.sh` and `slot-record.sh` (`codeteam-slot`), `warm-lock-record.sh` (the warm lock record).
`tests/zone/integration/test_check_cache.py` checks that `run_check` reuses a clean result only for the same command and checker: a
changed command runs and its failure is returned, the same command is answered from the stored result, a result
without a command is not reused, a clean result stored by an earlier checker at the same path is not reused, and the replacement Python checker then fails the file's syntax error, and the stored command quotes the path; `test_check_exit_five_could_not_run` checks that a check command exiting 5 is a could-not-run refusal that shows the check's verdict lines (the refusal row), stores no result (the cache row), makes `run_check` return `CHECK_COULD_NOT_RUN` (the status row), and makes `zone-tool check` exit 7 with `zone-check: could not run` and no FAILS (the check-cli row); `tests/zone/integration/test_zone_tool_check_cmd.py::test_make_check_group_scope` checks that `make zone-check` with no command-line `GROUP` or `TARGET` runs the check with `GROUP` unset (even with `GROUP` or `CODETEAM_TEST_GROUP` in the environment), that a command-line `GROUP` is passed through, that a direct `zone-tool check` passes the run's group and keeps its own result apart from the all-groups one, and that `ZONE_CHECK_ALL_GROUPS` in the environment changes nothing. `test_run_check_invokes_only_the_check_without_timeout` checks the same GROUP and scope (` group=all`) at `run_check`, and with rows `blind-all-groups`, `blind-integration` and `non-one-all-groups` (scope `pk/A`, `pk/A`, and `pk/A group=all`) that `ZONE_CHECK_GROUP_BLIND=1` keeps no group part and any other value keeps it; `test_check_group_blind` (`tests/zone/integration/test_zone_tool_check_group_blind.py`) checks that with `ZONE_CHECK_GROUP_BLIND=1` and `ZONE_CHECK_CMD` set one clean check answers the all-groups, unit and integration runs (row `blind-command`, one run), that without the flag all three run (`default-command`), and that the flag without `ZONE_CHECK_CMD` leaves `make check` running all three (`blind-make-fallback`); `test_check_target_cache` checks that an
environment `TARGET` leaves `make zone-check` a native check, and that a command-line `TARGET` runs `cargo check
--manifest-path <DIR>/Cargo.toml --all-targets --target <triple>` at the root through this checkout's `bin/cargo` (the
stored command starts with it), is answered from its own result, and never answers a native check or another triple.
Each test-run refusal names the command that clears it: `make zone-check DIR=<dir>` (`test_zone_check_linter.py`),
`make zone-test-one DIR=<path>` with the key's group words, plus `make zone-test-one DIR=<dir> PYTEST_ARGS=-x` when a
failing pytest path (a folder or a .py file, never a script) is of another folder kind than the group, or is an unnamed
.py file in a kinds run outside the unit group; in kinds mode such a path gets only the -x line, no `DIR=<path>`
line (`tests/zone/integration/test_zone_tool_guard_paths.py`, its other-kind-* rows), and `zone-tool grant
<worktree> <DIR and the key's group/env words>` (`tests/zone/integration/test_guard_commands.py`; its one, none and several match
rows: `tests/zone/integration/test_zone_tool_grant_key.py`).
`tests/zone/integration/test_zone_tool_guard_paths.py::test_submit_check_exit_five_could_not_run` checks that `job submit` with a check that exits 5 prints REFUSED with could-not-run wording, exits 7, queues nothing and stores no check result;
`test_check_prints_verdict_and_full_output_path` in the same file checks that `zone-tool check` prints the check's verdict lines and the path of its full output, not its output;
`tests/zone/integration/test_zone_tool_run_check.py` checks that the check runs alone, with no timeout (`test_run_check_invokes_only_the_check_without_timeout`) and the could-not-run values (`test_could_not_run_values`: `CHECK_COULD_NOT_RUN` is falsy and neither False nor None; `CouldNotRunRefusal` is its text).
`tests/zone/integration/test_zone_check_linter.py` runs the real zone.mk `make zone-check` and `make zone-test-one`
with a stand-in stock linter taking paths: a finding fails the check, a `make zone-test-one` of that dir is refused
with zone-tool's exit 5, the check's verdict printed and nothing queued, a clean dir passes, switching the command on an unchanged tree runs the new one, and with no
`ZONE_CHECK_CMD` the `make check` fallback runs.

The zone-tool package tests live under `tests/zone/`. Run pytest on `tests/zone/unit` for unit tests.
Set `CODETEAM_TEST_GROUP=integration` for `tests/zone/integration` or `CODETEAM_TEST_GROUP=validation` for `tests/zone/validation`.
zone-tool test-one picks the group by the deepest kind folder (`CODETEAM_KINDS_BY_NAME=1`); `tests/zone/conftest.py` holds fixtures only.
The shell budget cases live in `tests/zone/integration/test_wait_defaults.py`, group selection in `test_guard_commands.py`,
and hang precedence in `test_hang.py`. zone-tool's clean tests live in `tests/zone/unit/test_clean_tree.py`. Make argument and key checks live in `tests/zone/integration/test_make_arguments.py`. Other team scripts still live in `zone/tests/`.
The `*real.py` files drive real ccwuji and Git, most of them through the `ccwuji_sandbox` fixture of `zone/tests/integration/conftest.py`; the landing tool's integration step runs them (`codeteam-land` check_integration, the zone with `CODETEAM_TEST_GROUP=integration`). Validation: the gated cases of `zone/tests/*.sh` listed below; `make zone-test-one DIR=zone` with `CODETEAM_TEST_GROUP=validation` runs them. The zone tool's real-tool tests (real ccjin and ccwuji, and the v5.5 zone test step with vitest output) live in `tests/zone/validation/` and run in the `zone-tool-tests-validation` check (level validation, `CODETEAM_TEST_GROUP=validation`). They never run in the unit or integration checks. Stage 6's `codeteam-land validate-suite` does not: it runs only the repo's `tests/integration` and `tests/validation` folders (`cmd_validate_suite`, `folder_at_once`). Each `zone/tests/*.sh` runs in every group and gates its own cases (with `CODETEAM_KINDS_BY_NAME=1`, `shell_skip_kind` skips it outside the unit group unless it expands `$CODETEAM_TEST_GROUP` or `$GROUP`, which `shell_test_kind` otherwise reads as kind unit); a `.sh` or non-test `.py` script in `zone/tests/integration` or `zone/tests/validation` runs only in that folder's group (`_test_one_plan`, `_kind_folder_group`). The gated shell scripts stay in `zone/tests/` because each gates its own cases (some keep ungated cases for the unit group), not because zone-tool looks only there.

Validation group. A validation test is a measurement against a threshold and nothing else; Stage 6 runs `tests/validation` (the team's `validation_tests`). The following cases run only with `CODETEAM_TEST_GROUP=validation`, because they are full drives of a real runner, process or git (R-29, R-33 item 1): they wait on a runner, process, clock or detached warm, or depend on a case that does: `buildq-e2e.sh` cases 1-6, `slot-record.sh` (all 14 checks), `slot-queue.sh` cases 1-7, 10-16 and 18, `slot-wrapper-loop.sh` (both cases), `buildq-restart.sh` (all 19 checks), `warm-lock-record.sh` checks 1-3, `buildq-sched.sh` checks 1-11, 14-17, 19-20, 22-32, 36-46, 48-50, 52-55 and 57-64 (all 54 of them: every scenario runs a real runner), and both `tests/zone/validation/test_make_records.py` and `tests/zone/validation/test_make_job.py` (real nested make and zone-tool commands), `zone-guard-lane-folders.sh` and `zone-guard-wo-trees.sh` (each runs the real zone-guard hook on real git fixtures). The unit run prints a `skip` line for each listed case or check, except those four whole files, which print one each. `buildq-restart.sh`, `slot-record.sh`, `slot-queue.sh`, `slot-wrapper-loop.sh` and `buildq-e2e.sh` are validation-only: the unit and integration runs skip them (one `skip` line per case or check in a unit or integration run). Run one file with `CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/<file>`.
`zone/tests/integration/test_agent_effort_guard_hook.py` and `zone/tests/integration/test_agent_effort_guard_lead_start_gate.py` hold the agent-effort-guard hook's 46 and 36 cases respectively, which run the hook as a subprocess (one of them a copy of it in a scratch repo); their module-level skips leave them out unless `CODETEAM_TEST_GROUP=integration` is set. `zone/tests/integration/test_codeteam_ccwuji_core_real.py` drives real ccwuji and real git in the team's sandbox (`ccwuji_sandbox`), with the same skip.

A wait a test in `zone/tests` makes (a loop on a file, a state or a pid, a wait on a background job, a Python `subprocess` call) has no deadline of its own, bar the two land tests below: the build-queue suites' polls go through buildq-lib's `wait_until`, which waits until its event with no time limit; a plain wait on a process has none; the buildq python integration waits have none. A foreground command runs to the end and the test waits for it (no-timeouts). The land tests in `zone/tests/integration` make their `git`, `jj`, `codeteam-land` and notify calls with no deadline of their own, with two exceptions that keep one as their own named failure: `test_land_local_check_no_machine_lock.py` and `land-team-skills-tracked.py`. A hang is caught by zone-tool's hang watch on the run, not by the test. Stand-in processes a test starts and then kills (fake runners, lock holders) keep their own behaviour, and a wait inside the code a test drives (`bin/zone-tool`, `bin/codeteam-slot`, `share/codeteam_jj.py`) is that code's own.

For race reproduction, `BUILDQ_RESTART_PS_DELAY` delays runner `ps` calls in `buildq-restart.sh`; `WARM_LOCK_HOOK_DELAY` delays the seed-index call after warm launch in `warm-lock-record.sh` (all in seconds). The warm-lock test clears inherited `CODETEAM_*` and other session settings, isolates HOME and Git config, and checks for its per-run names in the live repo.

## Swift

- Framework: Swift Testing (kits and libs), XCTest (GUI)
- Location and naming:
- Fixtures and helpers:
- Run: `make zone-test-one DIR=<folder>`, or `make zone-test` for the zone suite
- Example test:

## Rust

- Framework: `#[test]`, integration tests in `tests/`
- Location and naming:
- Fixtures and helpers:
- Run: `make zone-test-one DIR=<folder>`, or `make zone-test` for the zone suite. On a team without Jin, `test-one`
  runs a crate's `tests/<stem>.rs` as `cargo test -p <package> --test <stem>` in the unit group, whether the lane owns
  the crate as a folder or file by file. Outside landing, Rust tests run only in
  the unit group. In a repo with its own test-one, a Rust integration target runs as
  `make zone-test-one DIR=<crate>/tests/<target>` outside a request folder (it records `integration`), or by file with
  `GROUP=integration`; outside landing, `zone-tool test-one` refuses a Rust target outside unit. A repo whose own
  test-one supports exact module selection can opt in with `[env] CODETEAM_TEST_ONE_RUST_MODULES = "1"`; then a
  module file below `tests/<target>/` with a `main.rs` or sibling `<target>.rs` root is grouped as integration when
  the group is unset. The repo's test-one must run only that module and refuse an empty selection. Zone-tool's own
  Cargo planner maps declared module files to their owning target and module filter; an undeclared chain, missing owner
  or invalid path is refused, exit 5. See the Cargo test module and declared Rust module sections in SPEC.md.
  Outside landing and unit, `test-one` refuses a crate folder, root workspace or `.rs` file with no planned run (exit 5).
  The refusal lists `make zone-test-one DIR=<crate> GROUP=unit` for each crate whose unit plan holds a cargo run,
  joining multiple commands with `; ` and never using `DIR=.`.
  At landing (`CODETEAM_LANDING=1`), outside unit, a crate folder runs each `tests/*.rs`, `tests/<dir>/main.rs`,
  and named in-crate `[[test]]` path, root crates included, alongside planned Python or shell tests, after a Swift
  run, or with a file-narrowed `PYTEST_ARGS` plan. A declared test name wins over the file stem. `CODETEAM_RIT_SELECTOR`
  filters non-unit Cargo legs: one word is a Cargo test-name filter; several are passed after `--` as libtest filters.
  It is not passed to unit Cargo legs. A workspace-only folder is refused with its members named, as are a crate
  outside the worktree and a crate with no integration targets. If no Cargo leg runs a test, test-one refuses with
  exit 5, even if other tests ran; a real failure wins. When Swift and Cargo both run, their combined exit ranks 1
  before 5 before 6. These refusals never record `NO TESTS`. Integration tests run at G4 and landing; validation runs
  after landing.
- Example test:

## Python

- Framework: pytest; files named `test_*.py` or `*_test.py`
- Location and naming:
- Fixtures and helpers:
- Run: `make zone-test-one DIR=<folder or test file>`
- Example test:

## Shell

- Framework: the `*.sh` files in a `tests/` folder, each a bash script that passes or fails by its exit status (by
  convention it prints `ok`/`PASS` and `FAIL` lines). A file named `run.sh` is never run by zone.mk's `test-one`: it
  is a manual runner. With `CODETEAM_KINDS_BY_NAME=1`, a script outside a repo test folder runs only in its folder's
  kind; one under no `unit`, `integration` or `validation` folder runs only in the unit run unless it reads
  `$CODETEAM_TEST_GROUP` or `$GROUP`.
- Location and naming:
- Fixtures and helpers:
- Run: `make zone-test-one DIR=<folder>`
- Example test:
