"""zone-tool test: run a test command under the hang watch and keep its record, or on a ccjin team ask ccjin
(cmd_test)."""
# Named apart from its symbol: a test_*.py or *_test.py file is collected by pytest and read as a test by
# scripts/interface/is_test_file.py.
# Over 150 lines: one run's whole life (lock, record hit, run under the hang watch, record; a ccjin team's branch
# hands off to ccjin_zone_test); the nested output and run_result share the process and the log.
import re as _re
import sys
from pathlib import Path

from dan.zone.ports import local_time
from dan.model.files import record_text
from dan.zone._file_seconds import DURATION_LINE, DURATIONS_HEADER
from dan.zone._test_options import _test_options
from dan.zone._zone_dir import _zone_dir
from dan.zone.answer_from_record import answer_from_record
from dan.zone.cargo_filtered_none import cargo_filtered_none
from dan.zone.ccjin_nested import inside_run
from dan.zone.ccjin_zone_run import ccjin_zone_test
from dan.zone.commit_state import commit_state
from dan.zone.empty_legs import ran_no_test
from dan.zone.group_ran_none import group_ran_none
from dan.zone.hang_sample import hang_sample
from dan.zone.hang_wait import hang_wait
from dan.zone.jin_team import jin_version
from dan.zone.load_span import LoadSpan
from dan.zone.placeholder_only import placeholder_only
from dan.zone.proof import prove
from dan.zone.record_hit import record_hit
from dan.zone.record_path import record_path
from dan.zone.run_group import test_group
from dan.zone.wait_for_lock import wait_for_lock
from dan.zone.whole_set_refused import whole_set_refused
from dan.zone.write_run_record import write_run_record

# A disk-full run says nothing about the code, so it must not become a cached FAIL.
OUT_OF_SPACE = ("no space left on device", "database or disk is full", "out of space")
# Matched case-insensitively on the line itself: lowercasing can change a line's length ('İ' becomes two code
# points), so offsets found in a lowercased copy would not fit the original.
OUT_OF_SPACE_RE = _re.compile("|".join(map(_re.escape, OUT_OF_SPACE)), _re.I)
# Likewise a run whose package graph never resolved: no test ran (moot #3858, 2026-11-11: two xcodebuilds racing on one
# SourcePackages tree left a cached FAIL that refused the retry).
PACKAGE_FAULT_RE = _re.compile(_re.escape("could not resolve package dependencies"), _re.I)
# And xcodebuild's refusal when another build holds the same build database: nothing was built or tested (moot #3870,
# 2026-11-11: nine recheck builds fell back to running at once in land/itest and one was cached as FAIL).
BUILD_DB_RE = _re.compile(_re.escape("two concurrent builds running in the same filesystem location"), _re.I)
# The exit code of a run that is refused rather than run: a request folder's non-unit run of a folder
# (whole_set_refused) here and in job submit, and in job submit also the test guards' refusals, except a check that
# could not run (COULD_NOT_RUN, below; guard_run.py says what they are).
# The exit of zone-tool check, and of a job submit refused, when the check could not run (the check command exited 5):
# not a failure of the code.
from dan.zone.constants import REFUSED

FAULTS = (("out of space", OUT_OF_SPACE_RE), ("package resolution", PACKAGE_FAULT_RE), ("build database in use", BUILD_DB_RE))


def cmd_test(args, *, ports):
    """zone-tool test [--cached] [--single] [--timeout SECONDS] [--key TEXT] [--salt TEXT] [--scope DIR] -- <test command>

    --key      record this run under its own name (a package, a filter) instead of
               the zone suite's record; `make zone-test-one` uses it.
    --salt     what else the test set depends on besides the code (a lane's CODETEAM_OWNS,
               in a repo with no Makefile); kept in the record, and a record answers
               --cached or --single only when its salt is this one too. The code hash
               stays the code's alone, so test-status and covered need no salt.

    --cached   a record for exactly this code (or, with --scope, for the same scope with nothing
               in it changed), the same salt, the same test command and the same kinds mode answers
               without running (2026-10-22: 63% of suite runs repeated an unchanged tree within the
               hour; D386: a changed command runs). With CODETEAM_KINDS_BY_NAME=1 (exactly 1 after
               strip) the record says "kinds": "by-name" and answers only runs with it; without it the
               record has no "kinds" and answers only runs without it. A run with it on is recorded
               by-name whatever its command, including landing's direct runs of a repo test folder,
               where the folder already names the kind.
    --single   one run at a time per worktree and key; a second caller waits for the first,
               then is answered only by a matching PASS or FAIL record with the same salt and command (a FAIL of a DIR
               answers as record_hit says).
    --timeout  accepted as --timeout SECONDS or --timeout=SECONDS and ignored; no effect since v5.2.
               CODETEAM_HANG_WINDOW (default 600 s) and CODETEAM_HANG_CPU_PCT (default 1) govern
               HUNG: no output and tree CPU below the threshold over a whole window. There is
               no absolute runtime limit. A nonzero run matching an OUT_OF_SPACE, package-resolution or build-database phrase is BROKEN unless
               it is HUNG; neither HUNG nor BROKEN answers --cached or --single.
               Any other nonzero run whose test-one output holds 'ran no test' legs and no other failed test-one leg
               (ran_no_test) is FAIL with exit 1 and that reason; any other nonzero run is FAIL with its own exit. A run that exits
               0 is FAIL with exit 1 when its group is integration
               or validation, its --scope DIR's Package.swift (the worktree's own when no package lies between) declares a test target of that group and its whole
               output counts no test (group_ran_none); FAIL with exit 1 when its whole output shows no test ran
               and, in a unit run, its cargo test-result lines filtered out more than 0 tests, or, in an integration
               or validation run whose output holds a cargo test-result line, its --scope DIR's package (the worktree
               when none, or with no --scope) holds .rs files that are test files by path (is_test_file, with the
               team's test_globs) under a folder of that group (cargo_group_tests), whatever the filtered count
               (cargo_filtered_none), unless CODETEAM_RIT_SELECTOR is set to a non-blank value; else NO TESTS when its whole output says no test
               ran (lane_ran_no_tests), else PASS. A --scope DIR that placeholder_only accepts is NO TESTS
               without running the command: `test-one: DIR: no tests` goes to stdout and the log. NO TESTS
               keeps exit 0 and answers neither --cached nor --single, so it runs again.
    --scope    DIR: the record stands until something DIR's tests can touch changes (scope_dirs),
               not until anything in the worktree changes; `make zone-test-one` passes its DIR.
               A hit through the scope alone restamps the record with the current whole-tree
               hash, and still needs the same salt. A DIR holding only placeholder files, with no
               package at or above it (placeholder_only), runs nothing and records NO TESTS.
    pytest's durations lines and their header go to the log only, not to stdout or the record's tail; the record's
    file_seconds gives the seconds per test file read from the whole log (_file_seconds; {} when none).
    A request folder's non-unit-group run of a folder or the lane's whole set (whole_set_refused, on the --scope DIR,
    else the lane's zone) is refused before any record answers or the command runs: its REFUSED line, exit 5, no lock,
    no record, the command not run.
    Jin 2 proves the tree after that refusal check. On a Jin 1 team, ccjin answers instead (ccjin_zone_test): no lock, no record
    answers and nothing is written under .test-record* or zone-test-commits.jsonl. The given command runs only as
    one ccjin command check, for a --scope folder that is no zone or a run a narrowing variable narrows. The exit is
    ccjin_zone_test's: 0 all proven, 1 a check failed, NO_CHECKS no check at the run's level, NO_VERDICT any other
    end.
    A child in the same Jin 1 worktree runs the given command directly and returns its exit.
    With no options: run, record, return the exit code."""
    opts, cmd = _test_options(args)
    if not cmd:
        sys.exit("usage: zone-tool test [--cached] [--single] [--timeout SECONDS] [--key TEXT] [--salt TEXT] [--scope DIR] -- <test command>")
    cached, single = opts["--cached"], opts["--single"]
    key, salt, scope_arg = " ".join(opts["--key"].split()), opts["--salt"], opts["--scope"]
    root = Path(ports.git.root(str(ports.cwd)))
    if whole_set_refused(root, scope_arg or _zone_dir(ports=ports), ports=ports):
        return REFUSED
    version = jin_version(ports.env, ports=ports)
    if version == 2:
        return prove(root, ports=ports)
    if inside_run(root, ports=ports):
        # Re-selecting the lane here could invoke the parent check again under its widen lock.
        return ports.proc.run(cmd, cwd=str(root), env=ports.env, capture="inherit", stdin=None).returncode
    if version == 1:
        return ccjin_zone_test(root, scope_arg, cmd, ports=ports)
    lock = None
    if single:
        path = Path(ports.git.git_dir(str(root))) / (f"zone-test-{record_path(root, key).stem[13:]}.lock" if key else "zone-test.lock")
        def try_lock() -> bool:
            nonlocal lock
            lock = ports.files.lock(path, mode=0o666, timeout=0)
            return lock is not None
        # Waiting is not testing: schedule output eight times per runner backstop window.
        every = ports.rules.hang_settings(ports.env)[0] / 4
        wait_for_lock(try_lock, ports.clock.monotonic, ports.clock.sleep, lambda line: print(line, flush=True),
                      every, min(1.0, every))
    try:
        return _run(root, key, salt, scope_arg, cmd, cached, single, ports=ports)
    finally:
        if lock is not None:
            ports.files.unlock(lock)


def _run(root, key, salt, scope_arg, cmd, cached, single, *, ports):
    import signal
    hit, _, before, scope, sbefore = record_hit(root, key, salt, scope_arg, " ".join(cmd), ports=ports)
    if (cached or single) and hit:
        return answer_from_record(root, key, hit, before, ports=ports)
    commit, clean = commit_state(root, ports=ports)
    group = test_group(ports.env)
    start = local_time(ports.clock)
    # CPU seconds of the run (all its child processes) and the machine's load across it (at the start, at each
    # hang-watch poll, at the end), so test time can be compared fairly whatever else the machine is doing (Bob,
    # 2026-10-29). CPU time barely moves with load; wall does.
    ru0 = ports.usage(); load = LoadSpan(ports.load)
    # 2026-10-29 (Bob: evidence is a tool, not ceremony): keep the run's output with its record, so a reviewer can
    # read the assertion failures of a red run (or the counts of a green one) without anyone saving logs by hand.
    import collections
    log_path = record_path(root, key).with_suffix(".log")
    tail = collections.deque(maxlen=80)
    window, cpu_pct = ports.rules.hang_settings(ports.env)
    watch = ports.rules.hang_watch(window, cpu_pct, ports.clock.monotonic())
    poll = min(10, max(0.05, window / 20))
    # A build is not test run time (R-26, D585): the clock reads build seconds from the output, timed from just
    # before the command starts, and the record keeps them as build_seconds (0.0 for a run that builds nothing).
    clock = ports.rules.build_clock()
    t0 = ports.clock.monotonic()
    ident = {"hash": before, "commit": commit, "clean": clean, "group": group, "scope": scope, "scope_hash": sbefore,
             "key": key, "salt": salt, "command": " ".join(cmd)}
    started = (start, t0, ru0, load)
    if scope_arg and placeholder_only(root, scope_arg, ports=ports):
        line = f"test-one: {scope_arg}: no tests"
        print(line, flush=True)
        ports.files.write_atomic(log_path, line + "\n")
        write_run_record(root, key, ident, started, clock, log_path, [line], 0, "NO TESTS", None, ports=ports)
        return 0
    ports.files.write_atomic(log_path, "")
    pid = ports.proc.start_job(cmd, env=ports.env)
    out = sys.stdout
    out_of_space = None

    stopped = False

    def output(raw):
        nonlocal out_of_space
        if stopped:
            return
        line = record_text(raw, "replace")
        seen = ports.clock.monotonic()
        watch.output(seen)
        clock.line(seen - t0, line)
        if out_of_space is None:
            stripped = line.strip()
            for label, pattern in FAULTS:
                m = pattern.search(stripped)
                if m:
                    # Shift the capped excerpt to keep the phrase, not just the line's prefix.
                    lo = max(0, min(m.start(), len(stripped) - 200))
                    out_of_space = (label, stripped[lo:lo + 200])
                    break
        ports.files.append(log_path, line)
        # pytest's durations block (test-one asks for every test's) goes to the log only, for file_seconds: it
        # follows the failures, and in the tail it would push them out.
        if not (DURATION_LINE.match(line) or DURATIONS_HEADER.match(line.rstrip("\n"))):
            out.write(line); out.flush(); tail.append(line.rstrip("\n"))

    join = ports.proc.pump_lines(pid, output)

    def run_result():
        nonlocal stopped
        try:
            rc, reason = hang_wait(pid, watch, ports.clock.monotonic, lambda: hang_sample(pid, load, ports=ports), poll, ports=ports)
            if reason is not None:
                ports.proc.kill_tree(pid, signal.SIGTERM)
                if ports.proc.wait(pid, timeout=15) is None:
                    ports.proc.kill_tree(pid, signal.SIGKILL)
                    ports.proc.wait(pid)
                rc = 124
                print(f"zone-test: HUNG: {reason}; stopped the run and every process under it",
                      file=sys.stderr, flush=True)
            join(10)
        except KeyboardInterrupt:
            ports.proc.kill_tree(pid, signal.SIGTERM)
            raise
        finally:
            stopped = True
        if reason is not None:
            return rc, "HUNG", reason
        if rc != 0 and out_of_space is not None:
            label, excerpt = out_of_space
            print(f"zone-test: BROKEN ({label}): {excerpt}", flush=True)
            return rc, "BROKEN", f"{label}: {excerpt}"
        # The whole log, not the 80-line tail: test-one's "no tests" and leg lines can sit above a long build's output.
        lines = ports.files.read_text(log_path, errors="replace").splitlines()
        # Exit 1, not 0 or run_planned's own: the run's exit is what a landing's step reads (dan.landing.landing.outcomes).
        if rc != 0 and (no_test := ran_no_test(lines)):
            print(f"zone-test: FAIL: {no_test}", flush=True)
            return 1, "FAIL", no_test
        if rc != 0:
            return rc, "FAIL", None
        # Exit 1, not 0, for the same reason.
        if ran_none := group_ran_none(root, scope_arg, group, lines, ports=ports):
            print(f"zone-test: FAIL: {ran_none}", flush=True)
            return 1, "FAIL", ran_none
        # Exit 1, not 0, for the same reason.
        if filtered := cargo_filtered_none(lines, ports.env, root, scope_arg, ports=ports):
            print(f"zone-test: FAIL: {filtered}", flush=True)
            return 1, "FAIL", filtered
        return rc, "NO TESTS" if ports.rules.lane_ran_no_tests(lines) else "PASS", None

    rc, result, reason = run_result()
    write_run_record(root, key, ident, started, clock, log_path, list(tail), rc, result, reason, ports=ports)
    return rc
