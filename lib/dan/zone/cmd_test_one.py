"""Prove a Jin worktree's whole tree, or run one folder or file."""
import os
import sys
from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone._kind_runs import _kind_runs
from dan.zone._pytest_args import _pytest_args
from dan.zone._pytest_files import _pytest_files
from dan.zone.cargo_folder_refused import cargo_folder_refused
from dan.zone.cargo_landing_runs import cargo_landing_runs
from dan.zone.cargo_source_refused import cargo_source_refused
from dan.zone.ccjin_unselected import ccjin_unselected
from dan.zone.comma_dir_refused import comma_dir_refused
from dan.zone.constants import REFUSED
from dan.zone.jin_team import jin_team
from dan.zone.lane_run_tmpdir import lane_run_tmpdir
from dan.zone.narrowed_no_run import narrowed_no_run
from dan.zone.plan import plan_tests
from dan.zone.proof import prove
from dan.zone.run_dir_group import run_dir_group
from dan.zone.run_group import test_group
from dan.zone.run_planned import run_planned
from dan.zone.run_swift_target import run_swift_target
from dan.zone.swift_suites import run_swift, swift_plan
from dan.zone.whole_set_refused import whole_set_refused
from dan.zone.whole_set_swift_target import whole_set_swift_target
from dan.zone.zone_python import zone_python

DURATIONS = ["--durations=0", "--durations-min=0", "--rootdir=."]


def cmd_test_one(args, *, ports):
    if len(args) != 1 or not args[0]:
        sys.exit("usage: zone-tool test-one <DIR>")
    target = args[0]
    root = Path(ports.git.root(str(ports.cwd)))
    if comma_dir_refused(root, target, ports=ports):
        return 2
    jin = jin_team(ports.env, ports=ports)
    if not jin:
        ports, _, refusal = run_dir_group(root, target, entry="test-one", ports=ports)
        if refusal:
            print(refusal, file=sys.stderr)
            return REFUSED
    allowed = None if jin else whole_set_swift_target(root, target, ports=ports)
    if whole_set_refused(root, target, ports=ports, swift_target_ok=allowed is not None):
        return REFUSED
    if jin:
        if ccjin_unselected(root, target, ports=ports):
            return REFUSED
        return prove(root, ports=ports)
    return _run_target(root, target, allowed, ports=ports)


def _run_target(root: Path, target: str, allowed, *, ports) -> int:
    if allowed is None:
        return _run_paths(root, target, ports=ports)
    swift_rc = run_swift_target(root, target, allowed.package, allowed.names, allowed.group, ports=ports)
    if not allowed.package_root:
        return swift_rc
    paths_rc = _run_paths(root, target, ports=ports)
    return swift_rc or paths_rc


def _run_paths(root: Path, target: str, *, ports) -> int:
    paths = ports.rules.dir_paths(target, root, ports.env, matches=ports.matches, canonical=ports.files.resolve)
    if paths is None:
        return 2
    kinds = ports.rules.kinds_mode(ports.env) is not None
    group = test_group(ports.env)
    landing = cargo_landing_runs(root, target, group, ports=ports)
    if landing is None:
        return REFUSED
    _, environ, words = _pytest_args([], ports.env)
    if not words and paths == [(target, False)]:
        swift = swift_plan(root, target, ports=ports)
        if swift is not None:
            return _run_swift_and_landing(swift, landing, root, target, group, kinds, environ, ports=ports)
    narrowed = _pytest_files(words, root, group, ports=ports)
    if narrowed is None:
        runs, kind_words = _planned(paths, root, group, kinds, rust_root=root, ports=ports)
        runs = list(dict.fromkeys([*runs, *landing]))
        if not runs and (runs := _unplanned_runs(root, target, group, ports=ports)) is None:
            return REFUSED
        runs, environ, words = _pytest_args(runs, ports.env)
        if (rc := narrowed_no_run(runs, target, ports=ports)) is not None:
            return rc
        words = kind_words + words
    else:
        runs, words = narrowed
        runs = [*runs, *landing]
    return _run_legs(root, target, group, kinds, runs, environ, words, ports=ports)


def _run_swift_and_landing(swift, landing, root: Path, target: str, group: str, kinds: bool, environ, *, ports) -> int:
    """The worse exit of the two: a failed test (1), then a refusal (5), then a run that ran no test (6)."""
    codes = [run_swift(swift, root, target, ports=ports)]
    if landing:
        codes.append(_run_legs(root, target, group, kinds, landing, environ, [], ports=ports))
    return min(filter(None, codes), default=0)


def _run_legs(root: Path, target: str, group: str, kinds: bool, runs, environ, words: list[str], *, ports) -> int:
    py = zone_python(ports.env)
    pytest, env = ports.rules.child_command({**environ, env_name("CODETEAM_TEST_GROUP"): group}, py, group, kinds)
    with lane_run_tmpdir(env, ports=ports) as run_env:
        return run_planned(runs, pytest[:6] + DURATIONS + pytest[6:] + words, py, root, run_env, target, ports=ports)


def _unplanned_runs(root: Path, target: str, group: str, *, ports) -> list[tuple[str, str]] | None:
    if cargo_folder_refused(root, target, group, ports=ports):
        return None
    if Path(target).suffix == ".rs":
        cargo_source_refused(root, target, group, ports=ports)
        return None
    return []


def _planned(paths, root, group, kinds, *, rust_root, ports):
    runs, skipped = [], []
    for rel, owned in paths:
        r, s = plan_tests(root / rel, rel, owned, group, kinds, rust_root=rust_root, ports=ports)
        runs += r
        skipped += s
    runs, skipped = list(dict.fromkeys(runs)), list(dict.fromkeys(skipped))
    kind_words = []
    if kinds or any(owned for _, owned in paths):
        runs, kind_skipped, kind_words = _kind_runs(runs, root, group, ports=ports)
        skipped += kind_skipped
    other_group = {}
    for s, why in skipped:
        if why == "run.sh":
            print(f"skipped {s}: run.sh is a manual runner")
        elif why == "helper":
            print(f"{s} is a helper module (no test function, no __main__); no run")
        else:
            other_group.setdefault((os.path.dirname(os.path.normpath(s)), why), []).append(s)
    for (folder, why), files in other_group.items():
        print(f"skipped {len(files)} test file(s) in {folder}: the {why} group's, and this run is {group}; "
              f"run them with {env_name('CODETEAM_TEST_GROUP')}={why}")
    return runs, kind_words
