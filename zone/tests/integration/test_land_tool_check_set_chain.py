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
        if kind == "order":
            case.trees = {wo: tmp_path / wo for wo in ("P", "Q", "X", "Z")}
        for wo, tree in case.trees.copy().items() if kind == "order" else (
            [("C", tmp_path / "C")] if kind not in ("pair", "two") else []
        ):
            case.trees[wo] = tree
            case.git(case.repo, "worktree", "add", "-b", f"request/{wo}", str(tree), case.base)
        (case.team.dir / "v55-sets.json").write_text(json.dumps({"NAME": {"named": "2026-12-23", "members": [
            {"zone": wo.lower(), "wo": wo} for wo in case.trees]}}))
        partners = ({"P": ["q/Q"], "Q": [], "X": ["q/Q", "z/Z"], "Z": ["p/P"]} if kind == "order"
                    else {"A": [], "B": ["a/A"], "C": ["b/B"]} if kind in ("linear", "two")
                    else {"A": ["b/B"], "B": ["a/A"], "C": ["a/A"]})
        monkeypatch.setattr(case.ports, "request_partners", lambda team, zone, wo: partners[wo])
        for wo in (("Q", "P", "Z", "X") if kind == "order" else case.trees):
            tree = case.trees[wo]
            case.git(case.repo, "branch", f"zone/{wo.lower()}", case.base)
            gitdir = Path(case.git(tree, "rev-parse", "--absolute-git-dir"))
            (gitdir / "wuji-folder.json").write_text(json.dumps({"kind": "request", "zone": wo.lower()}))
            case.team.save_wo({"zone": wo.lower(), "wo": wo, "workspace": wo, "tree": str(tree),
                               "bookmark": "main"})
            predecessor = ({"P": "Q", "Z": "P", "X": "Z"} if kind == "order" else
                           {"B": "A", "C": "B"} if kind in ("linear", "two") else {"C": "A"}).get(wo)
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
    pytest.param("linear", "same-tree", "A", 0, (), id="same-tree-rewrite"),
    pytest.param("linear", "joined", "A", 0, (), id="partner-joined-same-tree"),
    pytest.param("order", "rewrite", "Q", 2, ("P", "Z", "X"), id="dependency-order"),
    pytest.param("linear", "released", "A", 0, (), id="released-upstream"),
])
def test_tool_check_set_chain(chain_case, capsys, kind, action, member, expected, stale):
    case = chain_case(kind)
    if action != "none":
        assert tool_check_set(case.ports, case.team, "NAME") == 0
    old = case.git(case.trees[member or "A"], "rev-parse", "HEAD")
    if action == "same-tree":
        case.git(case.trees[member], "commit", "--amend", "-m", "same tree new commit")
        assert case.git(case.trees[member], "rev-parse", "HEAD") != old
        assert case.git(case.trees[member], "rev-parse", "HEAD^{tree}") == case.git(case.repo, "rev-parse", f"{old}^{{tree}}")
    elif action == "joined":
        joined = case.repo.parent / "joined-A"
        case.git(case.repo, "worktree", "add", str(joined), "zone/a")
        case.git(joined, "cherry-pick", "request/A")
        case.git(joined, "commit", "--amend", "-m", "joined A")
        assert case.git(joined, "rev-parse", "HEAD") != old
        assert case.git(joined, "rev-parse", "HEAD^{tree}") == case.git(case.repo, "rev-parse", f"{old}^{{tree}}")
        case.team.save_wo({**case.team.wo("A"), "joined": "2026-12-24T00:00:00",
                           "joined_tip": case.git(joined, "rev-parse", "HEAD")})
    elif action == "released":
        path = case.team.dir / "v55-sets.json"
        sets = json.loads(path.read_text())
        sets["NAME"]["members"][0]["outcome"] = "released"
        path.write_text(json.dumps(sets))
        (case.trees[member] / "extra.txt").write_text("new content\n")
        case.git(case.trees[member], "add", "extra.txt")
        case.git(case.trees[member], "commit", "--amend", "--no-edit")
    elif member:
        change(case, member, action != "gain")
    if action == "rebase":
        case.git(case.trees["B"], "rebase", "--onto", "request/A", old)
    heads = {wo: case.git(tree, "rev-parse", "HEAD") for wo, tree in case.trees.items()}
    records = {wo: path.read_bytes() for wo, path in case.records.items() if path.exists()}
    calls = case.calls.read_bytes() if case.calls.exists() else b""
    capsys.readouterr()
    result = tool_check_set(case.ports, case.team, "NAME")
    if action == "released":
        assert "stale pins" not in capsys.readouterr().out
    assert result == expected
    if expected == 0:
        return
    lines = capsys.readouterr().out.splitlines()
    line = next(line for line in lines if "REFUSED" in line)
    advice(case, line, stale)
    if stale == ("B", "C"):
        assert line.index("b:B") < line.index("c:C")
    if kind == "order":
        assert line.index(f"join P in {case.trees['P']}") < line.index(f"join Z in {case.trees['Z']}")
        assert line.index(f"join Z in {case.trees['Z']}") < line.index(f"join X in {case.trees['X']}")
    if "B" in case.trees:
        assert (f"join B in {case.trees['B']}" in line) == ("B" in stale)
    assert {wo: path.read_bytes() for wo, path in case.records.items()} == records
    assert case.calls.read_bytes() == calls
    assert {wo: case.git(tree, "rev-parse", "HEAD") for wo, tree in case.trees.items()} == heads


@pytest.mark.parametrize("kind,member,target,refused,stale", [
    pytest.param("cycle", "B", "C", True, ("A", "B", "C"), id="cycle-upstream"),
    pytest.param("linear", "A", "C", True, ("B", "C"), id="linear-upstream"),
    pytest.param("pair", "B", "A", False, (), id="cycle-own-partner"),
    pytest.param("linear", "A", "B", False, (), id="linear-own-staleness"),
    pytest.param("two", "A", "B", False, (), id="two-member-own-staleness"),
    pytest.param("two", "missing", "B", False, (), id="folderless-upstream-pins"),
])
def test_cmd_join_chain(chain_case, capsys, monkeypatch, kind, member, target, refused, stale):
    case = chain_case(kind)
    assert tool_check_set(case.ports, case.team, "NAME") == 0
    if member == "missing":
        case.team.save_wo({**case.team.wo("A"), "tree": str(case.repo.parent / "missing")})
    else:
        change(case, member, True)
    capsys.readouterr()

    class ReachedCheckpoint(Exception):
        pass

    def checkpoint(*args):
        raise ReachedCheckpoint

    monkeypatch.setattr(importlib.import_module("dan.landing.folders.join"), "save_push_checkpoint", checkpoint)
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

    with pytest.raises(ReachedCheckpoint):
        cmd_join(case.ports, case.team, SimpleNamespace(wo=target))
    output = capsys.readouterr()
    assert "refused" not in output.out
    assert "Traceback" not in output.out + output.err
