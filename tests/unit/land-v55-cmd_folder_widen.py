"""Unit contracts for the folder-widen command."""
import importlib
import posixpath
import sys
from pathlib import PurePosixPath
from types import SimpleNamespace
from unittest.mock import Mock, sentinel

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_cmd_folder_widen_unit")


VIRTUAL = "/virtual"


class VirtualPath(PurePosixPath):
    """A path whose resolve is lexical, so the command's tree comparison touches no file system."""

    def resolve(self):
        return VirtualPath(posixpath.normpath(self))


@pytest.fixture
def setup(monkeypatch):
    base = PurePosixPath(VIRTUAL)
    rec = {"workspace": "request-w", "tree": str(base / "request"), "paths": ["app"], "zone": "app"}
    file = SimpleNamespace(exists=Mock(return_value=True))
    team = SimpleNamespace(v55=True, wo_file=Mock(return_value=file), wo=Mock(return_value=rec))
    args = SimpleNamespace(wo="w", tree=str(base / "request"), check=False)
    widen = Mock(return_value=())
    config = Mock(return_value=sentinel.cfg)
    monkeypatch.setattr(cl, "widen_request_folder", widen, raising=False)
    monkeypatch.setattr(cl, "jj_config", config)
    monkeypatch.setattr(cl, "Path", VirtualPath)
    return SimpleNamespace(team=team, args=args, rec=rec, file=file, widen=widen, config=config, base=base)


def assert_noop(setup, capsys):
    assert cl.cmd_folder_widen(setup.team, setup.args) in (None, 0)
    setup.config.assert_not_called()
    setup.widen.assert_not_called()
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == ""


@pytest.mark.parametrize("case", ["non-v55", "missing-record"])
def test_folder_widen_noop(setup, capsys, case):
    if case == "non-v55":
        setup.team.v55 = False
    else:
        setup.file.exists.return_value = False
    assert_noop(setup, capsys)
    if case == "non-v55":
        setup.team.wo_file.assert_not_called()
    setup.team.wo.assert_not_called()


@pytest.mark.parametrize("case", ["no-workspace", "different-tree"])
def test_folder_widen_refuses_other_tree(setup, capsys, case):
    setup.args.tree = str(setup.base / "other")
    if case == "no-workspace":
        del setup.rec["workspace"]
    with pytest.raises(SystemExit) as exc:
        cl.cmd_folder_widen(setup.team, setup.args)
    assert exc.value.code == 2
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.endswith("\n")
    assert len(out.err.splitlines()) == 1
    assert out.err.startswith("folder-widen w: ")
    assert f"--tree {setup.args.tree}" in out.err
    assert out.err.rstrip().endswith(setup.rec["tree"])
    setup.config.assert_not_called()
    setup.widen.assert_not_called()


@pytest.mark.parametrize("tree, added, output", [
    pytest.param("other/../request", ("tao.toml", "dep"), "w: folder widened: tao.toml, dep\n", id="added"),
    pytest.param("request", (), "w: nothing to widen: checked 1 paths", id="no-added-paths"),
])
def test_matching_tree_widens(setup, capsys, tree, added, output):
    setup.args.tree = str(setup.base / tree)
    setup.widen.return_value = added
    assert cl.cmd_folder_widen(setup.team, setup.args) in (None, 0)
    setup.team.wo.assert_called_once_with("w")
    setup.config.assert_called_once_with(setup.team)
    setup.widen.assert_called_once_with(setup.team, setup.rec, sentinel.cfg)
    out = capsys.readouterr()
    if added:
        assert out.out == output
    else:
        assert len(out.out.splitlines()) == 1
        assert out.out.startswith(output)
    assert out.err == ""


def test_widen_error_exits_one_with_command_context(setup, capsys):
    setup.widen.side_effect = cl.codeteam_jj.JjError("set failed")

    with pytest.raises(SystemExit) as exc:
        cl.cmd_folder_widen(setup.team, setup.args)
    assert exc.value.code == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == "folder-widen w: set failed\n"


@pytest.mark.parametrize("case", ["config-value-error", "target-os-error", "sparse-jj-error"])
def test_check_error_exits_three(setup, capsys, monkeypatch, case):
    setup.args.check = True
    target = Mock(return_value=["app"])
    sparse = Mock(return_value=["app"])
    if case == "config-value-error":
        setup.config.side_effect = ValueError("empty base")
    elif case == "target-os-error":
        target.side_effect = OSError("unreadable")
    else:
        sparse.side_effect = cl.codeteam_jj.JjError("sparse failed")
    monkeypatch.setattr(cl, "request_folder_target", target, raising=False)
    monkeypatch.setattr(cl.codeteam_jj, "sparse_list", sparse)

    with pytest.raises(SystemExit) as exc:
        cl.cmd_folder_widen(setup.team, setup.args)
    assert exc.value.code == 3
    out = capsys.readouterr()
    assert out.out == ""
    assert len(out.err.splitlines()) == 1
    assert out.err.startswith("folder-widen w: ")
    setup.widen.assert_not_called()


@pytest.mark.parametrize("target, sparse, expected_output, expected_exit", [
    pytest.param(["app", "tao.toml"], ["."], "w: nothing missing: checked 2 paths\n", 0, id="whole-tree"),
    pytest.param(["app", "tao.toml"], ["app"], "w: paths missing: tao.toml\n", 1, id="some-missing"),
    pytest.param(["app/notes.md", "README", " README/"], ["app"], "w: paths missing: README\n", 1,
                 id="parent-covers-jj-top-level-file-listed-once"),
])
def test_check_outcome(setup, capsys, monkeypatch, target, sparse, expected_output, expected_exit):
    setup.args.check = True
    monkeypatch.setattr(cl, "request_folder_target", Mock(return_value=target), raising=False)
    monkeypatch.setattr(cl.codeteam_jj, "sparse_list", Mock(return_value=sparse))

    try:
        result = cl.cmd_folder_widen(setup.team, setup.args)
    except SystemExit as exc:
        result = exc.code
    setup.widen.assert_not_called()
    out = capsys.readouterr()
    assert out.out == expected_output
    assert out.err == ""
    assert (0 if result is None else result) == expected_exit


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
