# codechi:test zit
"""Landing owns scope selection. Package discovery and lock parsing have their own suites."""
import os
import subprocess
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.fakes.clock import FakeClock
from dan.integration.reach_answer import reach_answer
from dan.landing.interface_changes import callers
from dan.landing.reach.dependencies import reach
from dan.landing.validation.changes import touches_test
from dan.paths.fault_log import fault_log_path
from dan.testing.landing_folders import memory
from dan.zone.scope_dirs import scope_dirs

TREE = Path("/tree")


def workspace(zones, paths, deps=None, **cfg):
    ports = memory()
    for name in paths:
        path = TREE / name
        ports.files.ensure_folder(path.parent)
        ports.files.write_text(path, "x")
    ports.zone_tool = Mock(return_value=SimpleNamespace(scope_dirs=Mock(return_value=None)))
    ports.reach_answer = Mock(return_value=(set(), None))
    lanes = [{"name": name, "deps": values} for name, values in (deps or {}).items()]
    return ports, SimpleNamespace(zones=zones, m={"lanes": lanes}, cfg=cfg, c=cfg.get)


@pytest.mark.parametrize("path,mode,dependencies,expected", [
    ("bin/land", "direct", ["pipeline"], ["legacy", "pipeline", "runtime"]),
    ("tests/unit/land-x.py", "direct", ["pipeline"], ["pipeline"]),
    ("v2/x.py", "direct", ["runtime"], ["legacy", "loop"]),
    ("v2/x.py", "direct", ["missing"], ["legacy", "loop", "runtime"]),
    ("bin/land", "chain", ["pipeline"], ["legacy", "loop", "pipeline", "runtime"]),
    ("README.md", "chain", ["pipeline"], ["legacy"]),
])
def test_declared_dependencies(path, mode, dependencies, expected):
    zones = {"pipeline": ["bin/land", "tests/unit/land-*.py"], "runtime": ["roles"],
             "loop": ["v2"], "legacy": ["old"]}
    ports, team = workspace(zones, ["bin/land", "v2/x.py", "old/x.sh", "roles/run"],
                            {"pipeline": [], "runtime": dependencies, "loop": ["runtime"]}, reach=mode)
    assert reach(ports, team, TREE, [path]) == expected


@pytest.mark.parametrize("owned,content,declared,expected", [
    ("docs", "docs/a/b.md", False, ["other"]),
    ("empty", None, False, ["other"]),
    ("README.md", "README.md", False, ["other"]),
    ("notes", "notes/guide.txt", False, ["other"]),
    ("mixed", "mixed/sub/run.sh", True, ["other"]),
    ("mixed", "mixed/sub/run.sh", False, ["other", "owner"]),
    ("mixed", "mixed/.gitkeep", False, ["other", "owner"]),
    ("scripts", "scripts/run", True, ["other"]),
    ("scripts", "scripts/run", False, ["other", "owner"]),
])
def test_manifestless_scope(owned, content, declared, expected):
    ports, team = workspace({"owner": [owned], "other": ["pkg"]},
                            ["pkg/src", "mixed/plan.md", *([content] if content else [])],
                            {"owner": []} if declared else {}, docs_only_suffixes=[".md", ".txt"])
    ports.files.ensure_folder(TREE / "empty")
    ports.zone_tool().scope_dirs.side_effect = lambda tree, folder, depth: ["pkg"] if folder == "pkg" else None
    assert reach(ports, team, TREE, ["pkg/src"]) == expected
    if content:
        assert reach(ports, team, TREE, [content]) == ["owner"]


@pytest.mark.parametrize("mode,expected", [("direct", ["B", "R", "X"]), ("chain", ["A", "B", "R", "X"])])
def test_nested_package_and_dependency_depth(mode, expected):
    ports, team = workspace({name: [name] for name in "ABRX"}, ["A/x", "B/x", "R/rust/Cargo.toml", "X/x"],
                            reach=mode)

    def scope(tree, folder, depth):
        assert tree == TREE and depth == (1 if mode == "direct" else None)
        return {"A": ["A", "B"] + ([] if depth else ["X"]), "B": ["B", "X"],
                "X": ["X"], "R/rust": ["R/rust", "X"]}.get(folder)

    ports.zone_tool().scope_dirs.side_effect = scope
    assert reach(ports, team, TREE, ["X/x"]) == expected
    assert reach(ports, team, TREE, ["B/x"]) == ["A", "B"]


@pytest.mark.parametrize("locks,files,answer,base,expected,placed_only", [
    pytest.param(["Cargo.lock"], ["Cargo.lock"], None, "tip",
                 ([], [("Cargo.lock", "unreadable-lock")]), False, id="unreadable"),
    pytest.param(["Cargo.lock"], ["Cargo.lock", "b/x"], None, "tip",
                 (["b"], [("Cargo.lock", "unreadable-lock")]), False, id="unreadable-beside-code"),
    pytest.param(["Cargo.lock", "sub/Cargo.lock"], ["sub/Cargo.lock", "Cargo.lock"], None, "tip",
                 ([], [("Cargo.lock", "unreadable-lock"), ("sub/Cargo.lock", "unreadable-lock")]), False, id="two-unreadable"),
    pytest.param(["Cargo.lock"], ["Cargo.lock"], None, None,
                 ([], [("Cargo.lock", "no-base")]), False, id="no-base"),
    pytest.param(["x" * 240 + "/Cargo.lock"], ["x" * 240 + "/Cargo.lock"], None, "tip",
                 ([], [("x" * 240 + "/Cargo.lock", "unreadable-lock")]), False, id="long-unreadable"),
    pytest.param(["Cargo.lock"], ["Cargo.lock"], {"c"}, "tip", (["c"], []), False, id="known"),
    pytest.param(["Cargo.lock"], ["Cargo.lock"], set(), "tip", ([], []), False, id="none-reached"),
    pytest.param(["Cargo.lock"], ["Cargo.lock", "b/x"], None, "tip", ["b"], True, id="reach-placed-only"),
])
def test_unscoped_lock_reach(tmp_path, locks, files, answer, base, expected, placed_only):
    tree = tmp_path / "tree"
    tree.mkdir()
    for name in "abc":
        (tree / name).mkdir()
        (tree / name / "x").write_text("x")
    (tree / "Cargo.toml").write_text('[workspace]\nmembers = ["c"]\n')
    (tree / "c/Cargo.toml").write_text('[package]\nname = "c"\nversion = "0.1.0"\n')
    for lock in locks:
        (tree / lock).parent.mkdir(parents=True, exist_ok=True)
        if (tree / lock).parent != tree:
            ((tree / lock).parent / "Cargo.toml").write_text("[workspace]\n")
        (tree / lock).write_text("invalid = [\n" if answer is None else "version = 3\n")

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                              cwd=tree, check=True, capture_output=True, text=True).stdout.strip()

    git("init")
    git("add", ".")
    git("commit", "-m", "base")
    commit = git("rev-parse", "HEAD")
    if answer == {"c"}:
        (tree / "Cargo.lock").write_text('version = 3\n[[package]]\nname = "c"\nversion = "0.1.0"\n')
    git("add", "-A")
    git("commit", "--allow-empty", "-m", "tip")
    ports = SimpleNamespace(files=LocalFiles(), proc=ProcAdapter(), clock=FakeClock(), home=tmp_path / "home",
                            environment=lambda: os.environ.copy(), env={}, emit=print, stderr=memory().stderr)
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=ports))
    ports.reach_answer = partial(reach_answer, ports=ports)
    zones = {name: [name] for name in "abcd"}
    team = SimpleNamespace(zones=zones, m={"lanes": [{"name": name, "deps": []} for name in zones]},
                           cfg={}, c={}.get)
    if placed_only:
        assert reach(ports, team, tree, files, base=commit if base else None) == expected
    else:
        from dan.landing.reach.dependencies import reach_with_unplaced
        assert reach_with_unplaced(ports, team, tree, files, base=commit if base else None) == expected
    path = fault_log_path(ports.home)
    assert not path.exists() or not path.read_text().splitlines()


@pytest.mark.parametrize("base_lock,crates,base_kind,cause", [
    pytest.param(True, True, "commit", "deleted", id="deleted-crates-remain"),
    pytest.param(True, True, "none", "missing with no base and crates remaining", id="no-base-crates-remain"),
    pytest.param(True, True, "unknown", "base 0000000000000000000000000000000000000000 unreadable", id="unknown-base"),
    pytest.param(True, True, "torn", "torn", id="lock-unreadable-at-base"),
    pytest.param(True, False, "commit", None, id="deleted-no-crates"),
    pytest.param(False, True, "commit", None, id="absent-both"),
])
def test_deleted_unscoped_lock_reach(tmp_path, base_lock, crates, base_kind, cause):
    tree = tmp_path / "tree"
    tree.mkdir()
    for name in "abc":
        (tree / name).mkdir()
        (tree / name / "x").write_text("x")
    (tree / "Cargo.toml").write_text('[workspace]\nmembers = ["a"]\n')
    (tree / "a/Cargo.toml").write_text('[package]\nname = "a"\nversion = "0.1.0"\n')
    if base_lock:
        (tree / "Cargo.lock").write_text("version = 3\n")

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                              cwd=tree, check=True, capture_output=True, text=True).stdout.strip()

    git("init")
    git("add", ".")
    git("commit", "-m", "base")
    commit = git("rev-parse", "HEAD")
    if base_lock:
        (tree / "Cargo.lock").unlink()
    if not crates:
        (tree / "Cargo.toml").unlink()
        (tree / "a/Cargo.toml").unlink()
    git("add", "-A")
    git("commit", "--allow-empty", "-m", "tip")
    if base_kind == "torn":
        torn = git("rev-parse", f"{commit}^{{tree}}")
        (tree / ".git" / "objects" / torn[:2] / torn[2:]).unlink()
    ports = SimpleNamespace(files=LocalFiles(), proc=ProcAdapter(), clock=FakeClock(), home=tmp_path / "home",
                            environment=lambda: os.environ.copy(), env={}, emit=print, stderr=memory().stderr)
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=ports))
    ports.reach_answer = partial(reach_answer, ports=ports)
    zones = {name: [name] for name in "abcd"}
    team = SimpleNamespace(zones=zones, m={"lanes": [{"name": name, "deps": []} for name in zones]},
                           cfg={}, c={}.get)
    base = {"commit": commit, "torn": commit, "none": None,
            "unknown": "0000000000000000000000000000000000000000"}[base_kind]
    if cause == "deleted":
        cause = f"deleted since {commit} with crates remaining"
    if cause == "torn":
        cause = f"lock at {commit} unreadable"
    expected = ([], [("Cargo.lock", cause)] if cause else [])
    from dan.landing.reach.dependencies import reach_with_unplaced
    assert reach_with_unplaced(ports, team, tree, ["Cargo.lock"], base=base) == expected
    path = fault_log_path(ports.home)
    assert not path.exists() or not path.read_text().splitlines()


@pytest.mark.parametrize("path,cause,expected", [
    pytest.param("x/Cargo.toml", "unreadable-at-head", [("x/Cargo.toml", "unreadable-at-head")], id="unreadable-at-head"),
    pytest.param("x/Cargo.toml", "unreadable-at-base", [("x/Cargo.toml", "unreadable-at-base")], id="unreadable-at-base"),
    pytest.param("x/Cargo.toml", "no-base", [("x/Cargo.toml", "no-base")], id="no-base"),
    pytest.param("x/Cargo.toml", "missing-at-head", [], id="missing-at-head"),
    pytest.param("Cargo.lock", "unreadable-at-head", [("Cargo.lock", "unreadable-at-head")], id="lock-unreadable-at-head"),
])
def test_deleted_unscoped_non_lock_reach(tmp_path, path, cause, expected):
    tree = tmp_path / "tree"
    tree.mkdir()
    for name in "abc":
        (tree / name).mkdir()
        (tree / name / "x").write_text("x")
    if path == "Cargo.lock":
        (tree / "Cargo.toml").write_text('[workspace]\nmembers = ["a"]\n')
        (tree / "a/Cargo.toml").write_text('[package]\nname = "a"\nversion = "0.1.0"\n')
    ports = SimpleNamespace(files=LocalFiles(), proc=ProcAdapter(), clock=FakeClock(), home=tmp_path / "home",
                            environment=lambda: os.environ.copy(), env={}, emit=print, stderr=memory().stderr)
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=ports))
    ports.reach_answer = lambda tree, f, base, docs, owners: (None, cause)
    zones = {name: [name] for name in "abcd"}
    team = SimpleNamespace(zones=zones, m={"lanes": [{"name": name, "deps": []} for name in zones]},
                           cfg={}, c={}.get)
    from dan.landing.reach.dependencies import reach_with_unplaced
    assert reach_with_unplaced(ports, team, tree, [path], base="0" * 40) == ([], expected)


def test_touches_test_unscoped_lock(tmp_path):
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "other").mkdir()
    (tree / "other/x").write_text("x")
    (tree / "Cargo.lock").write_text("invalid = [\n")
    ports = SimpleNamespace(files=LocalFiles(), proc=ProcAdapter(), clock=FakeClock(), home=tmp_path / "home",
                            environment=lambda: os.environ.copy(), env={}, emit=print, stderr=memory().stderr)
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=ports))
    ports.reach_answer = partial(reach_answer, ports=ports)
    team = SimpleNamespace(zones={"app": ["app"], "other": ["other"]},
                           m={"lanes": [{"name": "app", "deps": []}, {"name": "other", "deps": []}]},
                           cfg={}, c={}.get)
    assert touches_test(ports, team, tree, "tests app (validation)", ["Cargo.lock"]) is True


@pytest.mark.parametrize("truncated", [False, True])
def test_interface_keeps_external_callers_and_incomplete_diagnostic(monkeypatch, truncated):
    ports, team = workspace({"A": ["A"], "B": ["B"]}, ["A/own.rs"])
    ports.graph, ports.which, ports.merged_bases = "codegraph", bool, set()
    seed = dict(name="own", path="A/own.rs", span="L1-L1", kind="function")
    changed = dict(path=seed["path"], hunks=[{"lines": [{"n": 1, "sign": "+"}]}])
    ports.interface_blast = Mock(return_value=({"changed": [changed], "seeds": [seed]}, None))
    note = {"interface_error": "callers own: incomplete"} if truncated else {}

    def zones(tool, tree, symbol, owner, zone):
        assert (tool, tree, symbol, zone) == ("codegraph", TREE, seed, "A")
        return [owner("B/caller.rs")], note

    ports.seed_zones = zones
    monkeypatch.setattr(callers, "own_base", Mock(return_value="tip"))
    row = {"tree": TREE, "zone": "A", "interface_error": "stale"}
    assert callers.interface_changes(ports, team, row) == {"own (A/own.rs:L1-L1)": ["B"]}
    assert row == {"tree": TREE, "zone": "A", **note}


@pytest.mark.parametrize("path,expected", [("A/schema/events.json", ["A", "B"]), ("A/x.py", ["A"])])
def test_contract_consumers_join_only_matching_files(path, expected):
    ports, team = workspace({name: [name] for name in "ABC"}, ["A/x.py", "B/x.py", "C/x.py"],
                            dict.fromkeys("ABC", []), contracts={"A/schema/*.json": ["B", "unknown"]})
    assert reach(ports, team, TREE, [path]) == expected
