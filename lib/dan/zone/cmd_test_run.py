"""Prove a Jin worktree or run a test command under the hang watch."""
import re as _re
import sys
from functools import partial
from pathlib import Path

from dan.zone.ports import local_time
from dan.model.files import record_text
from dan.zone.read_duration_line import read_duration_line
from dan.zone._test_options import _test_options
from dan.zone._zone_dir import _zone_dir
from dan.zone.answer_from_record import answer_from_record
from dan.zone.cargo_filtered_none import cargo_filtered_none
from dan.zone.ccjin_unselected import ccjin_unselected
from dan.zone.commit_state import commit_state
from dan.zone.empty_legs import ran_no_test
from dan.zone.group_ran_none import group_ran_none
from dan.zone.hang_sample import hang_sample
from dan.zone.hang_tree_sample import HangTreeSample
from dan.zone.hang_wait import hang_wait
from dan.zone.jin_team import jin_team
from dan.zone.load_span import LoadSpan
from dan.zone.placeholder_only import placeholder_only
from dan.zone.proof import prove
from dan.zone.record_hit import record_hit
from dan.zone.record_listing_path import record_listing_path
from dan.zone.record_path import record_path
from dan.zone.run_dir_group import run_dir_group
from dan.zone.run_group import test_group
from dan.zone.run_proof import run_proof
from dan.zone.run_stop_tree import stop_tree
from dan.zone.run_stopped import run_stopped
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
from dan.zone.constants import LISTED, REFUSED
from dan.zone.is_listing_run import is_listing_run
from dan.zone.refused_reason import refused_reason

FAULTS = (("out of space", OUT_OF_SPACE_RE), ("package resolution", PACKAGE_FAULT_RE), ("build database in use", BUILD_DB_RE))
_DURATIONS_HEADER = _re.compile(r"^=+ slowest (?:\d+ )?durations =+$")


def cmd_test(args, *, ports):
    opts, cmd = _test_options(args)
    if not cmd:
        sys.exit("usage: zone-tool test [--cached] [--single] [--timeout SECONDS] [--key TEXT] [--salt TEXT] [--scope DIR] -- <test command>")
    cached, single = opts["--cached"], opts["--single"]
    key, salt, scope_arg = " ".join(opts["--key"].split()), opts["--salt"], opts["--scope"]
    root = Path(ports.git.root(str(ports.cwd)))
    jin = jin_team(ports.env, ports=ports)
    refusal = None
    if not jin:
        ports, key, refusal = run_dir_group(root, scope_arg, key, entry="test", ports=ports)
    if not refusal and whole_set_refused(root, scope_arg or _zone_dir(ports=ports), ports=ports):
        return REFUSED
    if jin:
        if ccjin_unselected(root, scope_arg, ports=ports):
            return REFUSED
        stopped = run_stopped(ports)
        if stopped is not None:
            return run_proof(root, stopped, ports=ports)
        return prove(root, ports=ports)
    lock = None
    if single:
        path = Path(ports.git.git_dir(str(root))) / (f"zone-test-{record_path(root, key).stem[13:]}.lock" if key else "zone-test.lock")
        def try_lock() -> bool:
            nonlocal lock
            lock = ports.files.lock(path, mode=0o666, timeout=0)
            return lock is not None
        every = ports.rules.hang_settings(ports.env)[0] / 4
        wait_for_lock(try_lock, ports.clock.monotonic, ports.clock.sleep, lambda line: print(line, flush=True),
                      every, min(1.0, every))
    try:
        return _run(root, key, salt, scope_arg, cmd, cached or single, refusal, ports=ports)
    finally:
        if lock is not None:
            ports.files.unlock(lock)


def _run(root, key, salt, scope_arg, cmd, cached, refusal, *, ports):
    import signal
    hit, _, before, scope, sbefore = record_hit(root, key, salt, scope_arg, " ".join(cmd), ports=ports)
    if cached and hit and not refusal:
        return answer_from_record(root, key, hit, before, ports=ports)
    commit, clean = commit_state(root, ports=ports)
    group = test_group(ports.env)
    start = local_time(ports.clock)
    ru0 = ports.usage(); load = LoadSpan(ports.load)
    import collections
    listing = is_listing_run(ports.env)
    log_path = (record_listing_path(root, key).with_suffix(".listing.log") if listing
                else record_path(root, key).with_suffix(".log"))
    tail = collections.deque(maxlen=80)
    window, cpu_pct = ports.rules.hang_settings(ports.env)
    watch = ports.rules.hang_watch(window, cpu_pct, ports.clock.monotonic())
    poll = min(10, max(0.05, window / 20))
    clock = ports.rules.build_clock()
    t0 = ports.clock.monotonic()
    ident = {"hash": before, "commit": commit, "clean": clean, "group": group, "scope": scope, "scope_hash": sbefore,
             "key": key, "salt": salt, "command": " ".join(cmd)}
    started = (start, t0, ru0, load)
    overrides = dict.fromkeys(("PASS", "FAIL", "NO TESTS"), LISTED) if listing else {}
    if refusal or (scope_arg and placeholder_only(root, scope_arg, ports=ports)):
        line = refusal or f"test-one: {scope_arg}: no tests"
        rc, result = (REFUSED, "REFUSED") if refusal else (0, "NO TESTS")
        print(line, file=sys.stderr if refusal else sys.stdout, flush=True)
        ports.files.write_atomic(log_path, line + "\n")
        write_run_record(root, key, ident, started, clock, log_path, [line], rc,
                         overrides.get(result, result), refusal, ports=ports)
        return rc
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
                    lo = max(0, min(m.start(), len(stripped) - 200))
                    out_of_space = (label, stripped[lo:lo + 200])
                    break
        ports.files.append(log_path, line)
        if read_duration_line(line) is None and not _DURATIONS_HEADER.match(line.rstrip("\n")):
            out.write(line); out.flush(); tail.append(line.rstrip("\n"))

    def run_result(rc):
        if rc != 0 and out_of_space is not None:
            label, excerpt = out_of_space
            print(f"zone-test: BROKEN ({label}): {excerpt}", flush=True)
            return rc, "BROKEN", f"{label}: {excerpt}"
        lines = ports.files.read_text(log_path, errors="replace").splitlines()
        if rc != 0 and (refusal := refused_reason(lines)):
            return rc, "REFUSED", refusal
        if rc != 0 and (no_test := ran_no_test(lines)):
            print(f"zone-test: FAIL: {no_test}", flush=True)
            return 1, "FAIL", no_test
        if rc != 0:
            return rc, "FAIL", None
        if ran_none := group_ran_none(root, scope_arg, group, lines, ports=ports):
            print(f"zone-test: FAIL: {ran_none}", flush=True)
            return 1, "FAIL", ran_none
        if filtered := cargo_filtered_none(lines, ports.env, root, scope_arg, ports=ports):
            print(f"zone-test: FAIL: {filtered}", flush=True)
            return 1, "FAIL", filtered
        return rc, "NO TESTS" if ports.rules.lane_ran_no_tests(lines) else "PASS", None

    join = ports.proc.pump_lines(pid, output)
    try:
        tree = HangTreeSample(partial(ports.tree_cpu, pid), max(poll, 1.0))
        rc, reason = hang_wait(pid, watch, ports.clock.monotonic, lambda: hang_sample(load, tree),
                               poll, ports=ports, stopped=run_stopped(ports))
        if rc is None:
            rc = stop_tree(pid, 10 if reason is None else 15, ports=ports)
            if reason is None:
                result, reason = "BROKEN", "fallback job stopped"
            else:
                rc, result = 124, "HUNG"
                print(f"zone-test: HUNG: {reason}; stopped the run and every process under it",
                      file=sys.stderr, flush=True)
        join(10)
    except KeyboardInterrupt:
        ports.proc.kill_tree(pid, signal.SIGTERM)
        raise
    finally:
        stopped = True
    if reason is None:
        rc, result, reason = run_result(rc)
    write_run_record(root, key, ident, started, clock, log_path, list(tail), rc,
                     overrides.get(result, result), reason, ports=ports)
    return rc
