"""Prove a Jin worktree or run one folder or file."""
import os
import sys
from pathlib import Path

from dan.zone._pytest_args import _pytest_args
from dan.zone._pytest_files import _pytest_files
from dan.zone.cargo_legs_merged import cargo_legs_merged
from dan.zone.comma_dir_refused import comma_dir_refused
from dan.zone.jin_team import jin_team
from dan.zone.lane_run_tmpdir import lane_run_tmpdir
from dan.zone.narrowed_no_run import narrowed_no_run
from dan.zone.plan_legs import plan_legs
from dan.zone.proof import prove
from dan.zone.real_rel import real_rel
from dan.zone.run_group import test_group
from dan.zone.run_planned import run_planned
from dan.zone.swift_suites import run_swift, swift_plan
from dan.zone.whole_set_refused import whole_set_refused
from dan.zone.zone_python import zone_python

# Every pytest leg reports each test's setup, call and teardown seconds, however short, so the record can give the
# seconds per test file (zone-tool test's file_seconds); zone-tool test keeps these lines out of its tail and stdout.
# --rootdir=. sets the rootdir to the repo root (test-one's cwd), so nodeids are repo-relative whatever config file
# may appear; with none, it is the rootdir pytest picks anyway (the common ancestor of its paths and its cwd), so
# conftest.py files still load from the repo root down.
DURATIONS = ["--durations=0", "--durations-min=0", "--rootdir=."]


def cmd_test_one(args, *, ports):
    if len(args) != 1 or not args[0]:
        sys.exit("usage: zone-tool test-one <DIR>")
    target = args[0]
    root = Path(ports.git.root(str(ports.cwd)))
    if comma_dir_refused(root, target, ports=ports):
        return 2
    if whole_set_refused(root, target, ports=ports):
        return 5
    if jin_team(ports.env, ports=ports):
        return prove(root, ports=ports)
    paths = ports.rules.dir_paths(target, root, ports.env, matches=ports.matches, canonical=ports.files.resolve)
    if paths is None:
        return 2
    kinds = ports.rules.kinds_mode(ports.env) is not None
    _, environ, words = _pytest_args([], ports.env)
    if not words and paths == [(target, False)]:
        swift = swift_plan(root, target, ports=ports)
        if swift is not None:
            return run_swift(swift, root, target, ports=ports)
    group = test_group(ports.env)
    narrowed = _pytest_files(words, root, group, ports=ports)
    if narrowed is None:
        runs, kind_words = _planned(paths, root, group, kinds, ports=ports)
        runs, environ, words = _pytest_args(runs, ports.env)
        if (rc := narrowed_no_run(runs, target, ports=ports)) is not None:
            return rc
    else:
        runs, words = narrowed
        kind_words = []
    py = zone_python(ports.env)
    pytest, env = ports.rules.child_command({**environ, "CODETEAM_TEST_GROUP": group}, py, group, kinds)
    with lane_run_tmpdir(env, ports=ports) as run_env:
        return run_planned(runs, pytest[:6] + DURATIONS + pytest[6:] + kind_words + words, py, root, run_env, target, ports=ports)


def _planned(paths, root, group, kinds, *, ports):
    runs, skipped, words, planned = [], [], [], []
    for rel, owned in paths:
        planned.append(os.path.normpath(real_rel(root / rel, rel, ports=ports)[1]))
        legs, path_skipped, path_words = plan_legs(root / rel, rel, owned, group, kinds, ports=ports)
        runs += legs
        skipped += path_skipped
        words += path_words
    other_group = {}
    for s, why in dict.fromkeys(skipped):
        if why == "run.sh":
            print(f"skipped {s}: run.sh is a manual runner")
        else:
            other_group.setdefault((os.path.dirname(os.path.normpath(s)), why), []).append(s)
    for (folder, why), files in other_group.items():
        print(f"skipped {len(files)} test file(s) in {folder}: the {why} group's, and this run is {group}; "
              f"run them with CODETEAM_TEST_GROUP={why}")
    return cargo_legs_merged(list(dict.fromkeys(runs)), planned), list(dict.fromkeys(words))
