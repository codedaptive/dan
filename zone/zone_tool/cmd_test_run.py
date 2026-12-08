"""zone-tool test: run a test command under the hang watch and keep its record, or on a ccjin team ask ccjin
(cmd_test)."""
# Named apart from its symbol: a test_*.py or *_test.py file is collected by pytest and read as a test by
# scripts/interface/is_test_file.py.
# Over 150 lines: one run's whole life (lock, record hit, run under the hang watch, record; a ccjin team's branch
# hands off to ccjin_zone_test); the nested pump and run_result share the process, the pump thread and the log.
import fcntl
import functools
import os
import re as _re
import subprocess
import sys
import time

import codeteam_hang
from codeteam_build_clock import BuildClock
from lane_ran_no_tests import lane_ran_no_tests

from zone_tool._file_seconds import DURATION_LINE, DURATIONS_HEADER
from zone_tool._test_options import _test_options
from zone_tool._zone_dir import _zone_dir
from zone_tool.answer_from_record import answer_from_record
from zone_tool.cargo_filtered_none import cargo_filtered_none
from zone_tool.ccjin_zone_run import ccjin_zone_test
from zone_tool.commit_state import commit_state
from zone_tool.git_dir import git_dir
from zone_tool.group_ran_none import group_ran_none
from zone_tool.hang_sample import hang_sample
from zone_tool.hang_wait import hang_wait
from zone_tool.jin_team import jin_team
from zone_tool.kill_tree import kill_tree
from zone_tool.load_span import LoadSpan
from zone_tool.now import now
from zone_tool.placeholder_only import placeholder_only
from zone_tool.ran_no_test import ran_no_test
from zone_tool.record_hit import record_hit
from zone_tool.record_path import record_path
from zone_tool.run_group import test_group
from zone_tool.stale_folder import stale_folder
from zone_tool.top import top
from zone_tool.wait_for_lock import wait_for_lock
from zone_tool.whole_set_refused import whole_set_refused
from zone_tool.write_run_record import write_run_record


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
# The exit code of a run that is refused rather than run: a stale jj folder and a request folder's non-unit run of
# a folder (whole_set_refused) here and in job submit, and in job submit also the test guards' refusals, except a check
# that could not run (COULD_NOT_RUN, below; guard_run.py says what they are).
REFUSED = 5
# The exit of zone-tool check, and of a job submit refused, when the check could not run (the check command exited 5):
# not a failure of the code.
COULD_NOT_RUN = 7
FAULTS = (("out of space", OUT_OF_SPACE_RE), ("package resolution", PACKAGE_FAULT_RE), ("build database in use", BUILD_DB_RE))


def cmd_test(args):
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
    A stale jj folder (stale_folder) prints its refusal and returns 5 (REFUSED) before any record answers or the
    command runs, and no record is written. Next, a request folder's non-unit-group run of a folder or the lane's whole
    set (whole_set_refused, on the --scope DIR, else the lane's zone) is refused the same way: its REFUSED line, exit 5,
    no lock, no record, the command not run.
    On a ccjin team (jin_team), after those refusals, ccjin answers instead (ccjin_zone_test): no lock, no record
    answers and nothing is written under .test-record* or zone-test-commits.jsonl. The given command runs only as
    one ccjin command check, for a --scope folder that is no zone or a run a narrowing variable narrows. The exit is
    ccjin_zone_test's: 0 all proven, 1 a check failed, NO_CHECKS no check at the run's level, NO_VERDICT any other
    end.
    With no options: run, record, return the exit code."""
    import signal
    opts, cmd = _test_options(args)
    if not cmd:
        sys.exit("usage: zone-tool test [--cached] [--single] [--timeout SECONDS] [--key TEXT] [--salt TEXT] [--scope DIR] -- <test command>")
    cached, single = opts["--cached"], opts["--single"]
    key, salt, scope_arg = " ".join(opts["--key"].split()), opts["--salt"], opts["--scope"]
    root = top()
    if stale := stale_folder(root, os.environ):
        print(stale, flush=True)
        return REFUSED
    if whole_set_refused(root, scope_arg or _zone_dir()):
        return REFUSED
    if jin_team(os.environ):
        return ccjin_zone_test(root, key, scope_arg, cmd)
    lock = None
    if single:
        lock = open(git_dir(root) / (f"zone-test-{record_path(root, key).stem[13:]}.lock" if key else "zone-test.lock"), "a")
        def try_lock() -> bool:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return True
            except BlockingIOError:
                return False
        # Waiting is not testing: schedule output eight times per runner backstop window.
        every = codeteam_hang.settings(os.environ)[0] / 4
        wait_for_lock(try_lock, time.monotonic, time.sleep, lambda line: print(line, flush=True),
                      every, min(1.0, every))
    hit, _, before, scope, sbefore = record_hit(root, key, salt, scope_arg, " ".join(cmd))
    if (cached or single) and hit:
        return answer_from_record(root, key, hit, before)
    commit, clean = commit_state(root)
    group = test_group()
    start = now()
    # CPU seconds of the run (all its child processes) and the machine's load across it (at the start, at each
    # hang-watch poll, at the end), so test time can be compared fairly whatever else the machine is doing (Bob,
    # 2026-10-29). CPU time barely moves with load; wall does.
    import resource
    ru0 = resource.getrusage(resource.RUSAGE_CHILDREN); load = LoadSpan()
    # 2026-10-29 (Bob: evidence is a tool, not ceremony): keep the run's output with its record, so a reviewer can
    # read the assertion failures of a red run (or the counts of a green one) without anyone saving logs by hand.
    import collections, threading
    log_path = record_path(root, key).with_suffix(".log")
    tail = collections.deque(maxlen=80)
    window, cpu_pct = codeteam_hang.settings(os.environ)
    watch = codeteam_hang.HangWatch(window, cpu_pct, time.monotonic())
    poll = min(10, max(0.05, window / 20))
    # A build is not test run time (R-26, D585): the clock reads build seconds from the output, timed from just
    # before the command starts, and the record keeps them as build_seconds (0.0 for a run that builds nothing).
    clock = BuildClock()
    t0 = time.monotonic()
    ident = {"hash": before, "commit": commit, "clean": clean, "group": group, "scope": scope, "scope_hash": sbefore,
             "key": key, "salt": salt, "command": " ".join(cmd)}
    started = (start, t0, ru0, load)
    if scope_arg and placeholder_only(root, scope_arg):
        line = f"test-one: {scope_arg}: no tests"
        print(line, flush=True)
        log_path.write_text(line + "\n")
        write_run_record(root, key, ident, started, clock, log_path, [line], 0, "NO TESTS", None)
        return 0
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=1, text=True, errors="replace")
    logf = open(log_path, "w")
    # The sink bound at the run's start: the pump writes to it, not to whatever sys.stdout is later. A line after the
    # join (below) still reaches it once; logf is closed by then, so the pump stops at that line's logf.write.
    out = sys.stdout
    out_of_space = None
    def pump():
        nonlocal out_of_space
        for line in proc.stdout:
            seen = time.monotonic()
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
            logf.write(line)
            # pytest's durations block (test-one asks for every test's) goes to the log only, for file_seconds: it
            # follows the failures, and in the tail it would push them out.
            if not (DURATION_LINE.match(line) or DURATIONS_HEADER.match(line.rstrip("\n"))):
                out.write(line); out.flush(); tail.append(line.rstrip("\n"))
    pumper = threading.Thread(target=pump, daemon=True); pumper.start()
    def run_result():
        try:
            rc, reason = hang_wait(proc, watch, time.monotonic, functools.partial(hang_sample, proc, load), poll)
            if reason is not None:
                kill_tree(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    kill_tree(proc.pid, signal.SIGKILL)
                    proc.wait()
                rc = 124
                print(f"zone-test: HUNG: {reason}; stopped the run and every process under it",
                      file=sys.stderr, flush=True)
        except KeyboardInterrupt:
            kill_tree(proc.pid, signal.SIGTERM)
            raise
        pumper.join(timeout=10); logf.close()
        if reason is not None:
            return rc, "HUNG", reason
        if rc != 0 and out_of_space is not None:
            label, excerpt = out_of_space
            print(f"zone-test: BROKEN ({label}): {excerpt}", flush=True)
            return rc, "BROKEN", f"{label}: {excerpt}"
        # The whole log, not the 80-line tail: test-one's "no tests" and leg lines can sit above a long build's output.
        lines = log_path.read_text(errors="replace").splitlines()
        # Exit 1, not 0 or run_planned's own: the run's exit is what a landing's step reads (bin/land_v55/core/landing/step_outcome.py).
        if rc != 0 and (no_test := ran_no_test(lines)):
            print(f"zone-test: FAIL: {no_test}", flush=True)
            return 1, "FAIL", no_test
        if rc != 0:
            return rc, "FAIL", None
        # Exit 1, not 0, for the same reason.
        if ran_none := group_ran_none(root, scope_arg, group, lines):
            print(f"zone-test: FAIL: {ran_none}", flush=True)
            return 1, "FAIL", ran_none
        # Exit 1, not 0, for the same reason.
        if filtered := cargo_filtered_none(lines, os.environ, root, scope_arg):
            print(f"zone-test: FAIL: {filtered}", flush=True)
            return 1, "FAIL", filtered
        return rc, "NO TESTS" if lane_ran_no_tests(lines) else "PASS", None

    rc, result, reason = run_result()
    write_run_record(root, key, ident, started, clock, log_path, list(tail), rc, result, reason)
    return rc
