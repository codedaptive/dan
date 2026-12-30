# codechi:test zit
"""Request folder preparation happens only after its add succeeds."""
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import cut
from dan.landing.wo_trees import cut as wo_cut
from dan.model.errors import JjError
from dan.model.git import Worktree
from dan.paths.env_prefix import env_prefix
from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.fixture
def setup(monkeypatch):
    events = []
    root = Path("root")
    ports = folder_case(root, root_links=Mock(), now=lambda: "now", out=lambda *args: "base", actor="?",
                        link_team_skills=Mock(return_value=([], [])), build_dirs=Mock(return_value=[]),
                        exclude=Mock(side_effect=lambda *args: events.append("exclude")))
    team = RequestTeam(ports, root)
    ports.git_history.init(str(team.repo))
    ports.history.JjError = JjError
    ports.history.codeteam_ccwuji = Mock(return_value={"base": "merged-tip"})
    record = team.wo_file("w")
    path = root / "wo/app/w"
    monkeypatch.setattr(cut, "ensure_ccwuji_repo", Mock())
    monkeypatch.setattr(cut, "ensure_zone_folder", Mock(return_value=(root / "zone", "zone/app")))
    monkeypatch.setattr(cut, "zone_folder_paths", Mock(return_value=["app"]))
    ports.history.widen_folder = Mock(side_effect=lambda *args, **kw: events.append("widen"))
    ports.history.add_request_folder = Mock(side_effect=lambda *args, **kw: events.append("add"))
    monkeypatch.setattr(cut, "clone_build_output", Mock(side_effect=lambda *args: events.append("clone_build_output")))
    ports.prepare = Mock(side_effect=lambda *args: events.append("prepare"))
    remove = Mock(wraps=ports.files.remove)
    monkeypatch.setattr(ports.files, "remove", remove)
    return SimpleNamespace(team=team, path=path, record=record, ports=ports, remove=remove,
                           add=ports.history.add_request_folder, widen=ports.history.widen_folder,
                           clone_build_output=cut.clone_build_output, prepare=ports.prepare, events=events)


def test_prepare_once_after_add_before_exclude(setup):
    assert cut.wo_cut_folder(setup.ports, setup.team, "app", "w", None) == setup.path
    setup.prepare.assert_called_once_with(setup.team, setup.path)
    assert setup.events == ["add", "clone_build_output", "prepare", "exclude"]
    setup.clone_build_output.assert_called_once_with(setup.ports, setup.team.root / "zone", setup.path)
    setup.widen.assert_not_called()


@pytest.mark.parametrize("record_gone", [False, True], ids=["record-present", "record-gone"])
def test_add_failure_does_not_prepare(setup, record_gone):
    error = JjError("add failed")

    def fail_add(*args, **kwargs):
        if record_gone:
            setup.ports.files.remove(setup.record)
        raise error

    setup.add.side_effect = fail_add
    with pytest.raises(Exception) as exc:
        cut.wo_cut_folder(setup.ports, setup.team, "app", "w", None)
    assert exc.value is error
    assert not setup.ports.files.exists(setup.record)
    setup.prepare.assert_not_called()
    setup.clone_build_output.assert_not_called()


def test_prepare_failure_propagates_and_keeps_record(setup):
    setup.prepare.side_effect = SystemExit(1)
    with pytest.raises(SystemExit) as exc:
        cut.wo_cut_folder(setup.ports, setup.team, "app", "w", None)
    assert exc.value.code == 1
    assert setup.ports.files.exists(setup.record)
    assert setup.team.wo("w")["tree"] == "root/wo/app/w"
    setup.remove.assert_not_called()
    assert "exclude" not in setup.events


@pytest.mark.parametrize("made", [False, True], ids=["before-add", "after-add"])
def test_cut_waits_for_busy_folder(setup, monkeypatch, capsys, made):
    error = JjError("ccwuji folder busy")
    error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                    "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    sleep = Mock()
    monkeypatch.setattr(setup.ports.clock, "sleep", sleep)
    failing = setup.add

    def add(*args, **kwargs):
        if failing.call_count == 1:
            if made:
                setup.ports.files.ensure_folder(setup.path)
            raise error

    failing.side_effect = add
    try:
        result = cut.wo_cut_folder(setup.ports, setup.team, "app", "w", None)
    except JjError as exc:
        result = exc
    assert result == setup.path
    assert failing.call_count == (1 if made else 2) and sleep.call_count == 1
    if made:
        assert setup.widen.call_count == 1
        assert setup.widen.call_args.args == (setup.path, setup.team.wo("w")["paths"])
    assert setup.ports.files.exists(setup.record)
    setup.remove.assert_not_called()
    cut.ensure_zone_folder.assert_called_once_with(setup.ports, setup.team, "app", wait=True)
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and "pid 4242" in lines[0]


def test_add_failure_restores_exact_prior_bytes(setup):
    setup.ports.files.write(setup.record, b' { "prior" : true }\n')
    setup.add.side_effect = JjError("add refused")
    with pytest.raises(JjError, match="add refused"):
        cut.wo_cut_folder(setup.ports, setup.team, "app", "w", None)
    assert setup.ports.files.read_bytes(setup.record) == b' { "prior" : true }\n'


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, cut, 'link_team_skills', 'now', 'out', 'prepare', 'root_links')


def test_cut_records_workspace_and_expanded_paths_before_add(setup):
    goal, done = "  keep\nspacing ", " done\n"
    def add(repo, source, path, workspace, bookmark, paths, *, wait):
        assert not wait and path == setup.path
        assert setup.team.wo("w") == dict(wo="w", zone="app", tree=str(path), workspace=workspace,
                                          zone_folder=str(source), bookmark=bookmark, paths=paths, cut_paths=None,
                                          cut="now", base="base", zone_boundary="base", v55=True, goal=goal, done=done)
        assert (workspace, bookmark, paths) == ("rwt-w", "zone/app", ["app"])
        setup.ports.files.ensure_folder(path)
        raise OSError("add interrupted after creation")
    setup.add.side_effect = add
    with pytest.raises(OSError, match="interrupted"):
        cut.wo_cut_folder(setup.ports, setup.team, "app", "w", None, goal=goal, done=done)
    assert setup.ports.files.is_dir(setup.path) and setup.team.wo("w")["workspace"] == "rwt-w"


def test_cut_registers_workspace_with_ccwuji(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    binary = shutil.which(ccwuji_binary(os.path.expanduser))
    if binary is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    home = tmp_path / "home"
    local_bin = home / ".local/bin"
    local_bin.mkdir(parents=True)
    (local_bin / "ccwuji").symlink_to(binary)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = tmp_path / "repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app/file").touch()
    (repo / "v2/bin").mkdir(parents=True)
    (repo / "v2/bin/codeteam2").touch()
    (repo / "other").mkdir()
    (repo / "other/file").touch()
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "app", "v2/bin", "other"),
                 ("commit", "-m", "base")):
        subprocess.run(["git", *args], cwd=repo, check=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\nv55 = true\n'
                        'root_files = ["v2/bin"]\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    path = cut.wo_cut_folder(ports, team, "app", "CUT", None)
    assert ports.history.wuji.status(path)["request"] == "rwt-CUT"
    assert team.wo("CUT")["workspace"] == "rwt-CUT"
    assert (path / "v2/bin/codeteam2").is_file()
    assert not (path / "other").exists()


@pytest.mark.parametrize(
    "status_error,remove_fails,reason",
    [
        pytest.param(True, False, "git could not find the git dir of /x/dan-proof", id="status-error"),
        pytest.param(False, False, "ccwuji status returned no base", id="no-base"),
        pytest.param(True, True, "git could not find the git dir of /x/dan-proof", id="remove-fails"),
    ],
)
def test_producer_cut_refuses_without_base(setup, status_error, remove_fails, reason):
    name_producer(setup)
    setup.add.side_effect = lambda repo, source, path, *args, **kwargs: setup.ports.files.ensure_folder(path)
    setup.ports.history.codeteam_ccwuji = Mock(side_effect=JjError(reason)) if status_error else Mock(return_value={})
    setup.ports.git_history.worktrees = Mock(return_value=[
        Worktree(str(setup.path), "", "refs/heads/req/app/rwt-w")])
    setup.ports.history.wuji.remove = Mock(side_effect=(
        JjError("remove refused") if remove_fails else lambda repo, name: setup.ports.files.remove_tree(setup.path)
    ))
    assert not setup.ports.files.exists(setup.record)
    with pytest.raises(JjError) as exc:
        cut.wo_cut_folder(setup.ports, setup.team, "app", "w", None, parent="F")
    assert "base not recorded" in str(exc.value)
    assert reason in str(exc.value)
    if remove_fails:
        assert "remove refused" in str(exc.value)
    else:
        assert not setup.ports.files.exists(setup.path)
    setup.ports.history.codeteam_ccwuji.assert_called_once_with(["status"], setup.path, actor=None)
    setup.ports.history.wuji.remove.assert_called_once_with(setup.team.repo, setup.path)
    assert not setup.ports.files.exists(setup.record)
    setup.prepare.assert_not_called()
    setup.clone_build_output.assert_not_called()


def test_producer_side_merge_becomes_both_recorded_boundaries(setup):
    name_producer(setup)
    setup.ports.history.codeteam_ccwuji = Mock(return_value={"base": "merged-tip"})
    cut.wo_cut_folder(setup.ports, setup.team, "app", "w", None, parent="F")
    assert setup.add.call_args.args[4] == ["zone/app", "zone/lib"]
    setup.ports.ensure_zone_branch.assert_called_once_with(setup.team, "lib")
    record = setup.team.wo("w")
    assert record["parent"] == "F"
    assert record["base"] == record["zone_boundary"] == "merged-tip"


@pytest.mark.parametrize("recorded,code,children", [(True, None, ["w"]), (False, 4, [])],
                         ids=["retried", "parent-not-recorded"])
def test_child_cut_needs_a_recorded_parent_and_can_be_retried(setup, monkeypatch, recorded, code, children):
    setup.team.zones = {"app": ["app"]}
    create = Mock(return_value=setup.path)
    monkeypatch.setattr(wo_cut, "wo_cut_folder", create)
    if recorded:
        setup.ports.features.cut("F")
    args = SimpleNamespace(zone="app", wo="w", goal="g", done="d", parent="F")
    exits = []
    for _ in range(2):
        try:
            wo_cut.cmd_wo_cut(setup.ports, setup.team, args)
        except SystemExit as refused:
            exits.append(refused.code)
    assert exits == ([] if code is None else [code, code])
    assert create.call_count == (2 if code is None else 0)
    if recorded:
        assert [child.id for child in setup.ports.features.feature("F").children] == children


def name_producer(setup) -> None:
    setup.ports.features.cut("F")
    setup.ports.features.cut("p", parent="F", group="lib")
    setup.ports.features.cut("w", parent="F", group="app", depends_on=("p",))
    setup.ports.ensure_zone_branch = Mock(return_value="zone/lib")
