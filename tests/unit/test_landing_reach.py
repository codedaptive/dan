# codechi:test zit
"""Landing owns scope selection. Package discovery and lock parsing have their own suites."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.interface_changes import callers
from dan.landing.reach.dependencies import reach
from landing_cases import memory

TREE = Path("/tree")


def workspace(zones, paths, deps=None, **cfg):
    ports = memory()
    for name in paths:
        path = TREE / name
        ports.files.ensure_folder(path.parent)
        ports.files.write_text(path, "x")
    ports.zone_tool = Mock(return_value=SimpleNamespace(scope_dirs=Mock(return_value=None)))
    ports.unscoped_reach = Mock(return_value=set())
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


@pytest.mark.parametrize("answer,files,expected", [
    (None, ["Cargo.lock"], []),
    (None, ["Cargo.lock", "b/x"], ["b"]),
    ({"c"}, ["Cargo.lock"], ["c"]),
    (set(), ["Cargo.lock"], []),
])
def test_unscoped_lock_uses_base_and_unknown_answer_reaches_no_extra_zones(answer, files, expected):
    ports, team = workspace({name: [name] for name in "abcd"}, ["a/x", "b/x", "c/x"], dict.fromkeys("abcd", []))
    ports.unscoped_reach.return_value = answer
    assert reach(ports, team, TREE, files, base="tip") == expected
    assert ports.unscoped_reach.call_args.args[:4] == (TREE, "Cargo.lock", "tip", (".md",))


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
