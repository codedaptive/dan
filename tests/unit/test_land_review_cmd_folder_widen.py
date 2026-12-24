# codechi:test zit
"""Unit contracts for the folder-widen command."""

from pathlib import PurePosixPath
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.folders.command as subject
import pytest
from dan.model.errors import JjError
from dan.model.process import Result
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401

VIRTUAL = "/virtual"


@pytest.fixture
def setup(ports, monkeypatch, tmp_path):
    base = PurePosixPath(VIRTUAL)
    rec = {"workspace": "request-w", "tree": str(base / "request"), "paths": ["app"], "zone": "app"}
    file = tmp_path / "record"
    ports.files.write_text(file, "record")
    team = SimpleNamespace(v55=True, wo_file=Mock(return_value=file), wo=Mock(return_value=rec))
    args = SimpleNamespace(wo="w", tree=str(base / "request"), check=False, paths=[])
    widen = Mock(return_value=())
    monkeypatch.setattr(subject, "widen_request_folder", lambda deps, *args: widen(*args))
    ports.workflow.sparse_list = Mock()
    return SimpleNamespace(team=team, args=args, rec=rec, file=file, widen=widen, base=base)


def assert_noop(ports, setup, capsys):
    assert subject.cmd_folder_widen(ports, setup.team, setup.args) in (None, 0)
    setup.widen.assert_not_called()
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == ""


@pytest.mark.parametrize("case", ["non-v55", "missing-record"])
def test_folder_widen_noop(ports, setup, capsys, case):
    if case == "non-v55":
        setup.team.v55 = False
    else:
        ports.files.remove(setup.file)
    assert_noop(ports, setup, capsys)
    if case == "non-v55":
        setup.team.wo_file.assert_not_called()
    setup.team.wo.assert_not_called()


@pytest.mark.parametrize("case", ["no-workspace", "different-tree"])
def test_folder_widen_refuses_other_tree(ports, setup, capsys, case):
    setup.args.tree = str(setup.base / "other")
    if case == "no-workspace":
        del setup.rec["workspace"]
    with pytest.raises(SystemExit) as exc:
        subject.cmd_folder_widen(ports, setup.team, setup.args)
    assert exc.value.code == 2
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.endswith("\n")
    assert len(out.err.splitlines()) == 1
    assert out.err.startswith("folder-widen w: ")
    assert f"--tree {setup.args.tree}" in out.err
    assert out.err.rstrip().endswith(setup.rec["tree"])
    setup.widen.assert_not_called()


@pytest.mark.parametrize(
    "tree, added, output",
    [
        pytest.param("other/../request", ("tao.toml", "dep"), "w: folder widened: tao.toml, dep\n", id="added"),
        pytest.param("request", (), "w: nothing to widen: checked 1 paths", id="no-added-paths"),
    ],
)
def test_matching_tree_widens(ports, setup, capsys, tree, added, output):
    setup.args.tree = str(setup.base / tree)
    setup.widen.return_value = added
    assert subject.cmd_folder_widen(ports, setup.team, setup.args) in (None, 0)
    setup.team.wo.assert_called_once_with("w")
    setup.widen.assert_called_once_with(setup.team, setup.rec)
    out = capsys.readouterr()
    if added:
        assert out.out == output
    else:
        assert len(out.out.splitlines()) == 1
        assert out.out.startswith(output)
    assert out.err == ""


def test_widen_error_exits_one_with_command_context(ports, setup, capsys):
    setup.widen.side_effect = JjError("set failed")

    with pytest.raises(SystemExit) as exc:
        subject.cmd_folder_widen(ports, setup.team, setup.args)
    assert exc.value.code == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == "folder-widen w: set failed\n"


@pytest.mark.parametrize("case", ["target-os-error", "sparse-jj-error"])
def test_check_error_exits_three(ports, setup, capsys, monkeypatch, case):
    setup.args.check = True
    target = Mock(return_value=["app"])
    sparse = Mock(return_value=["app"])
    if case == "target-os-error":
        target.side_effect = OSError("unreadable")
    else:
        sparse.side_effect = JjError("sparse failed")
    monkeypatch.setattr(subject, "request_folder_target", target, raising=False)
    monkeypatch.setattr(ports.workflow, "sparse_list", sparse)

    with pytest.raises(SystemExit) as exc:
        subject.cmd_folder_widen(ports, setup.team, setup.args)
    assert exc.value.code == 3
    out = capsys.readouterr()
    assert out.out == ""
    assert len(out.err.splitlines()) == 1
    assert out.err.startswith("folder-widen w: ")
    setup.widen.assert_not_called()


@pytest.mark.parametrize(
    "target, sparse, expected_output, expected_exit",
    [
        pytest.param(["app", "tao.toml"], ["."], "w: nothing missing: checked 2 paths\n", 0, id="whole-tree"),
        pytest.param(["app", "tao.toml"], ["app"], "w: paths missing: tao.toml\n", 1, id="some-missing"),
        pytest.param(["app/x"], ["app"], "w: paths missing: app/x\n", 1, id="land-needs-exact-record"),
    ],
)
def test_check_outcome(ports, setup, capsys, monkeypatch, target, sparse, expected_output, expected_exit):
    setup.args.check = True
    monkeypatch.setattr(subject, "request_folder_target", Mock(return_value=target), raising=False)
    monkeypatch.setattr(ports.workflow, "sparse_list", Mock(return_value=sparse))

    try:
        result = subject.cmd_folder_widen(ports, setup.team, setup.args)
    except SystemExit as exc:
        result = exc.code
    setup.widen.assert_not_called()
    out = capsys.readouterr()
    assert out.out == expected_output
    assert out.err == ""
    assert (0 if result is None else result) == expected_exit


def test_explicit_paths_widen(ports, setup, capsys):
    setup.args.paths = ["lib/a.py", "docs"]
    setup.team.repo = "/virtual/repo"
    setup.team.save_wo = Mock()
    ports.proc.programs["git"] = lambda invocation: (0, Result(0, b"abc\n"))
    ports.workflow.file_list = Mock(return_value=["lib/a.py", "docs/readme.md"])
    ports.workflow.widen_folder = Mock(return_value=("lib/a.py", "docs"))

    assert subject.cmd_folder_widen(ports, setup.team, setup.args) in (None, 0)
    ports.workflow.widen_folder.assert_called_once_with(setup.rec["tree"], ("lib/a.py", "docs"), wait=False)
    setup.widen.assert_not_called()
    setup.team.save_wo.assert_not_called()
    out = capsys.readouterr()
    assert out.out == "w: folder widened: lib/a.py, docs\n"
    assert out.err == ""


@pytest.mark.parametrize(
    "path",
    [
        pytest.param("/etc/passwd", id="absolute"),
        pytest.param("../outside", id="parent"),
        pytest.param("lib/../../x", id="nested-parent"),
        pytest.param("", id="empty"),
        pytest.param("nope/missing.py", id="not-in-head"),
    ],
)
def test_explicit_paths_refused(ports, setup, capsys, path):
    setup.args.paths = [path]
    setup.team.repo = "/virtual/repo"
    ports.proc.programs["git"] = lambda invocation: (0, Result(0, b"abc\n"))
    ports.workflow.file_list = Mock(return_value=["lib/a.py", "docs/readme.md"])
    ports.workflow.widen_folder = Mock()

    with pytest.raises(SystemExit) as exc:
        subject.cmd_folder_widen(ports, setup.team, setup.args)
    assert exc.value.code == 2
    ports.workflow.widen_folder.assert_not_called()
    setup.widen.assert_not_called()
    out = capsys.readouterr()
    assert out.out == ""
    assert len(out.err.splitlines()) == 1
    assert out.err.startswith("folder-widen w: ")
    assert path in out.err


def test_check_reports_stale_file(ports, setup, capsys, monkeypatch):
    setup.args.check = True
    setup.team.save_wo = Mock()
    ports.workflow.widen_folder = Mock()
    monkeypatch.setattr(subject, "request_folder_target", Mock(return_value=["app", "tao.toml"]), raising=False)
    monkeypatch.setattr(ports.workflow, "sparse_list", Mock(return_value=["."]))
    ports.ting = "ccting"
    ports.which = Mock(return_value="ccting")

    def run(argv, **kwargs):
        if argv == [ports.ting, "checkpoint", "--json", setup.rec["tree"]]:
            return Result(0, b'{"head":"abc","pending":1,"fresh":false}')
        if argv[:3] == [ports.ting, "affected", "--json"]:
            assert argv[3:] == ["-p", setup.rec["tree"], "app"]
            return Result(0, b'{"changedFiles":["app"],"affectedTests":[],"staleFiles":["app/stale.py"]}')
        raise AssertionError(f"unexpected command: {argv}")

    monkeypatch.setattr(ports.proc, "run", run)
    assert subject.cmd_folder_widen(ports, setup.team, setup.args) in (None, 0)
    ports.workflow.widen_folder.assert_not_called()
    setup.widen.assert_not_called()
    setup.team.save_wo.assert_not_called()
    out = capsys.readouterr()
    assert "w: nothing missing: checked 2 paths\n" in out.out
    assert "app/stale.py" in out.out
    assert out.err == ""


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'jj_failures')
