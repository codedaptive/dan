# codechi:test zit
import importlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.checks.set_check import tool_check_set
from dan.landing.folders.join import cmd_join
from test_land_tool_check_set import set_setup


@pytest.fixture
def chain_case(set_setup, tmp_path, monkeypatch):
    def build(kind):
        case = set_setup
        case.manifest.write_text(case.manifest.read_text().replace('[land]\n', '[land]\nv55 = true\n'))
        case.team = case.ports.team(case.manifest)
        if kind != "pair":
            case.trees["C"] = tmp_path / "C"
            case.git(case.repo, "worktree", "add", "-b", "request/C", str(case.trees["C"]), case.base)
        (case.team.dir / "v55-sets.json").write_text(json.dumps({"NAME": {"named": "2026-12-23", "members": [
            {"zone": wo.lower(), "wo": wo} for wo in case.trees]}}))
        partners = {"A": [], "B": ["a/A"], "C": ["b/B"]} if kind == "linear" else {
            "A": ["b/B"], "B": ["a/A"], "C": ["a/A"]}
        monkeypatch.setattr(case.ports, "request_partners", lambda team, zone, wo: partners[wo])
        for wo, tree in case.trees.items():
            case.git(case.repo, "branch", f"zone/{wo.lower()}", case.base)
            gitdir = Path(case.git(tree, "rev-parse", "--absolute-git-dir"))
            (gitdir / "wuji-folder.json").write_text(json.dumps({"kind": "request", "zone": wo.lower()}))
            case.team.save_wo({"zone": wo.lower(), "wo": wo, "workspace": wo, "tree": str(tree),
                               "bookmark": "main"})
            predecessor = {"B": "A", "C": "B"}.get(wo) if kind == "linear" else {"C": "A"}.get(wo)
            if predecessor:
                case.git(tree, "merge", "--ff-only", f"request/{predecessor}")
            (tree / f"{wo.lower()}.txt").write_text(f"change {wo}\n")
            case.git(tree, "add", ".")
            case.git(tree, "commit", "-m", f"request {wo}")
        case.records = {wo: case.team.dir / "checks" / f"{wo}.jsonl" for wo in case.trees}
        return case
    return build


def change(case, wo, rewrite):
    tree = case.trees[wo]
    (tree / f"{wo.lower()}.txt").write_text(f"changed {wo} again\n")
    case.git(tree, "add", ".")
    case.git(tree, "commit", *(['--amend', '--no-edit'] if rewrite else ['-m', 'gain commit']))


def advice(case, output, members):
    for wo in members:
        assert f"{wo.lower()}:{wo}" in output
        assert f"codeteam-land {case.team.manifest} join {wo} in {case.trees[wo]}" in output
    assert f"codeteam-land {case.team.manifest} tool-check --set NAME" in output


@pytest.mark.parametrize("kind,action,member,expected,stale", [
    pytest.param("cycle", "rewrite", "B", 2, ("A", "B", "C"), id="cycle-rewrite"),
    pytest.param("pair", "gain", "B", 0, (), id="cycle-gain"),
    pytest.param("linear", "rewrite", "A", 2, ("B", "C"), id="linear-rewrite"),
    pytest.param("linear", "rebase", "A", 2, ("C",), id="linear-rewrite-rebased"),
    pytest.param("linear", "none", None, 0, (), id="linear-unmoved"),
    pytest.param("linear", "gain", "A", 0, (), id="linear-gain"),
])
def test_tool_check_set_chain(chain_case, capsys, kind, action, member, expected, stale):
    case = chain_case(kind)
    if action != "none":
        assert tool_check_set(case.ports, case.team, "NAME") == 0
    old = case.git(case.trees["A"], "rev-parse", "HEAD")
    if member:
        change(case, member, action != "gain")
    if action == "rebase":
        case.git(case.trees["B"], "rebase", "--onto", "request/A", old)
    heads = {wo: case.git(tree, "rev-parse", "HEAD") for wo, tree in case.trees.items()}
    records = {wo: path.read_bytes() for wo, path in case.records.items() if path.exists()}
    calls = case.calls.read_bytes() if case.calls.exists() else b""
    capsys.readouterr()
    assert tool_check_set(case.ports, case.team, "NAME") == expected
    if expected == 0:
        return
    lines = capsys.readouterr().out.splitlines()
    line = next(line for line in lines if "REFUSED" in line)
    advice(case, line, stale)
    if stale == ("B", "C"):
        assert line.index("b:B") < line.index("c:C")
    assert (f"join B in {case.trees['B']}" in line) == ("B" in stale)
    assert {wo: path.read_bytes() for wo, path in case.records.items()} == records
    assert case.calls.read_bytes() == calls
    assert {wo: case.git(tree, "rev-parse", "HEAD") for wo, tree in case.trees.items()} == heads


@pytest.mark.parametrize("kind,member,target,refused,stale", [
    pytest.param("cycle", "B", "C", True, ("A", "B", "C"), id="cycle-upstream"),
    pytest.param("linear", "A", "C", True, ("B", "C"), id="linear-upstream"),
    pytest.param("pair", "B", "A", False, (), id="cycle-own-partner"),
    pytest.param("linear", "A", "B", False, (), id="linear-own-staleness"),
])
def test_cmd_join_chain(chain_case, capsys, monkeypatch, kind, member, target, refused, stale):
    case = chain_case(kind)
    assert tool_check_set(case.ports, case.team, "NAME") == 0
    change(case, member, True)
    capsys.readouterr()
    if refused:
        case.ports.history.join = Mock()
        with pytest.raises(SystemExit) as stop:
            cmd_join(case.ports, case.team, SimpleNamespace(wo=target))
        assert stop.value.code == 3
        output = capsys.readouterr().out
        assert "refused C" in output
        if kind == "linear":
            advice(case, output, stale)
            assert output.index("b:B") < output.index("c:C")
        case.ports.history.join.assert_not_called()
        return

    class ReachedCheckpoint(Exception):
        pass

    def checkpoint(*args):
        raise ReachedCheckpoint

    monkeypatch.setattr(importlib.import_module("dan.landing.folders.join"), "save_push_checkpoint", checkpoint)
    with pytest.raises(ReachedCheckpoint):
        cmd_join(case.ports, case.team, SimpleNamespace(wo=target))
    assert "refused" not in capsys.readouterr().out
