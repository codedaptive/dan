# codechi:test zit
"""Removal identifies the exact zone and worktree."""
import json
import os
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.fakes.clock import FakeClock
from dan.fakes.team import RequestTeam
from dan.landing.folders import remove as folders_remove, reviews
from dan.landing.folders.cleanup import finish_joined_folder
from dan.landing.queue import commands
from dan.landing.review.idle_sweep import sweep_idle_folders
from dan.paths.env_prefix import env_prefix
from dan.program.wujiflow import workflow
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.fixture
def namesakes(tmp_path, monkeypatch):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    ports = folder_case(entry_path=lambda *args: None, security_findings=lambda tree: [])
    ports.files = LocalFiles()
    ports.proc = ProcAdapter()
    ports.here = Path(__file__).resolve().parents[3] / "bin"
    ports.bin_dir = tmp_path / "home" / "bin"
    (tmp_path / "home" / "zone").mkdir(parents=True)
    (tmp_path / "home" / "zone" / "zone.mk").write_text("clean:\n\t@:\n")
    ports.history = workflow(files=ports.files, proc=ports.proc, clock=ports.clock)
    ports.git_history = ports.history.git
    ports.history_git = ports.history._git
    team = RequestTeam(ports, root=tmp_path)
    team.zones = {"app": [], "web": []}
    isolate(monkeypatch, reviews, "security_findings")
    isolate(monkeypatch, folders_remove, "entry_path")
    isolate(monkeypatch, commands, "entry_path", "security_findings")

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                              cwd=team.repo, check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-b", "main")
    git("commit", "--allow-empty", "-m", "base")
    for zone in ("app", "web"):
        git("branch", f"zone/{zone}")

    class Wuji:
        def __init__(self):
            self.removed = []

        def remove(self, repo, folder, *, drop=False, wait=True):
            self.removed.append(folder)
            git("worktree", "remove", "--force", str(folder))

    ports.history.wuji = Wuji()

    def build(kind):
        paths = {zone: team.root / "wo" / zone / "X" for zone in ("app", "web")}
        branches = {zone: f"req/{zone}/rwt-X" if kind == "folder" else f"wo/{zone}/X"
                    for zone in paths}
        for zone, path in paths.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            git("worktree", "add", "-b", branches[zone], str(path), "main")
        git("worktree", "lock", "--reason", "held-by-test", str(paths["app"]))
        rec = {"wo": "X", "zone": "web", "tree": str(paths["web"])}
        if kind == "folder":
            rec.update(workspace="rwt-X", paths=["."], v55=True)
        else:
            rec["branch"] = branches["web"]
        team.save_wo(rec)
        return paths, branches

    return ports, team, git, build


@pytest.fixture
def other_branch(namesakes):
    ports, team, git, build = namesakes
    paths, branches = build("folder")
    git("branch", "-m", branches["app"], "req/app/rwt-other")
    branches["app"] = "req/app/rwt-other"
    git("-C", str(paths["web"]), "switch", "-c", "req/app/rwt-X")
    branches["web"] = "req/app/rwt-X"
    team.save_wo({"wo": "Y", "zone": "app", "tree": str(paths["app"]), "workspace": "rwt-X"})
    ports.clock = FakeClock(time.time() + 7 * 3600)
    return ports, team, git, paths, branches


def _locks(team, paths):
    locks = [Path((path / ".git").read_text().strip().removeprefix("gitdir: ")) / "locked"
             for path in paths.values() if path.is_dir()]
    return ({path: path.read_bytes() if path.exists() else None for path in locks},
            (team.repo / ".git/wuji/locks/folders.lock").exists())


def _registration(team, git, paths, branches, zones, locks=None):
    if locks is not None:
        before, folders = locks
        assert {path: path.read_bytes() if path.exists() else None for path in before} == before
        assert (team.repo / ".git/wuji/locks/folders.lock").exists() == folders
    listing = git("worktree", "list", "--porcelain").split("\n\n")
    for zone in zones:
        path = paths[zone]
        assert path.is_dir()
        assert any(f"worktree {path}\n" in row and f"branch refs/heads/{branches[zone]}" in row
                   for row in listing)
        assert git("rev-parse", "--verify", f"refs/heads/{branches[zone]}")
        gitdir = (path / ".git").read_text().strip().removeprefix("gitdir: ")
        assert (team.repo / ".git/worktrees") in Path(gitdir).parents
        assert Path(gitdir).is_dir()


def _untouched(team, git, paths, branches, original, locks):
    _registration(team, git, paths, branches, ("app", "web"), locks)
    assert team.wo_file("X").read_bytes() == original
    assert not team.wo_file("X").with_suffix(".retired.json").exists()


@pytest.mark.parametrize("joined", [
    pytest.param(True, id="joined-other-branch"),
    pytest.param(False, id="idle-other-branch"),
])
def test_sweep_idle_other_branch(other_branch, capsys, joined):
    ports, team, git, paths, branches = other_branch
    if joined:
        rec = team.wo("X")
        rec["joined"] = "2026-01-01T00:00:00Z"
        team.save_wo(rec)
        original = team.wo_file("X").read_bytes()
        target = paths["web"] / "target"
        target.mkdir()
        (target / "build-output").write_text("keep")
        (team.repo / ".git/info/exclude").write_text("target/\n")
        dropped = git("for-each-ref", "refs/wuji/dropped/")
        assert dropped == ""
    else:
        team.wo_file("X").unlink()
    locks = _locks(team, paths)

    sweep_idle_folders(team, ports=ports)

    _registration(team, git, paths, branches, ("app", "web"), locks)
    assert ports.history.wuji.removed == []
    assert not team.wo_file("X").with_suffix(".retired.json").exists()
    if joined:
        assert team.wo_file("X").read_bytes() == original
        assert target.is_dir()
        assert (target / "build-output").is_file()
        assert (target / "build-output").read_text() == "keep"
        assert git("for-each-ref", "refs/wuji/dropped/") == dropped
    else:
        assert not team.wo_file("X").exists()
    output = capsys.readouterr()
    text = output.out + output.err
    assert ("kept X:" if joined else f"kept {paths['web']}:") in text
    assert "refs/heads/req/app/rwt-X" in text
    assert "expected refs/heads/req/web/rwt-X" in text
    if joined:
        kept = [line for line in output.out.splitlines() if line.startswith("kept X:")]
        assert len(kept) == 1
        assert "folder-remove" not in kept[0]


@pytest.mark.parametrize("detached, found", [
    pytest.param(False, "refs/heads/req/app/rwt-X", id="other-branch"),
    pytest.param(True, "detached HEAD", id="detached"),
])
def test_finish_joined_other_branch(other_branch, capsys, detached, found):
    ports, team, git, paths, branches = other_branch
    if detached:
        git("-C", str(paths["web"]), "switch", "--detach")
    rec = team.wo("X")
    rec["joined"] = "2026-01-01T00:00:00Z"
    team.save_wo(rec)
    original = team.wo_file("X").read_bytes()
    locks = _locks(team, paths)
    target = paths["web"] / "target"
    target.mkdir()
    (target / "build-output").write_text("keep")
    dropped = git("for-each-ref", "refs/wuji/dropped/")
    assert dropped == ""

    result = finish_joined_folder(ports, team, rec)

    assert result is False
    if detached:
        _registration(team, git, paths, branches, ("app",), locks)
        assert paths["web"].is_dir()
        assert team.wo_file("X").read_bytes() == original
        assert not team.wo_file("X").with_suffix(".retired.json").exists()
    else:
        _untouched(team, git, paths, branches, original, locks)
    assert ports.history.wuji.removed == []
    assert target.is_dir()
    assert (target / "build-output").is_file()
    assert (target / "build-output").read_text() == "keep"
    assert git("for-each-ref", "refs/wuji/dropped/") == dropped
    kept = capsys.readouterr().out
    assert kept.startswith("kept X:")
    assert found in kept
    assert "expected refs/heads/req/web/rwt-X" in kept
    assert "folder-remove" not in kept


@pytest.mark.parametrize("case, name, expected", [
    pytest.param("wrong-zone", "app:X", 5, id="wrong-zone"),
    pytest.param("bare-ambiguous", "X", 5, id="bare-ambiguous"),
    pytest.param("right-zone", "web:X", 0, id="right-zone"),
    pytest.param("incident", "X", 5, id="incident"),
])
def test_folder_remove_exact_identity(namesakes, capsys, case, name, expected):
    ports, team, git, build = namesakes
    paths, branches = build("folder")
    if case == "incident":
        git("worktree", "remove", str(paths["web"]))
    original = team.wo_file("X").read_bytes()
    locks = _locks(team, paths)
    args = SimpleNamespace(wo=name, force=case == "incident", drop=False, reason=None)
    try:
        folders_remove.cmd_folder_remove(ports, team, args)
        result = 0
    except SystemExit as error:
        result = error.code
    assert result == expected
    errors = capsys.readouterr().err
    if case in ("wrong-zone", "bare-ambiguous"):
        for zone in ("app", "web"):
            assert f"{zone}:X  {paths[zone]}" in errors
        _untouched(team, git, paths, branches, original, locks)
        assert ports.history.wuji.removed == []
    elif case == "incident":
        assert f"app:X  {paths['app']}" in errors
        _registration(team, git, paths, branches, ("app",), locks)
        assert team.wo_file("X").read_bytes() == original
        assert not team.wo_file("X").with_suffix(".retired.json").exists()
        assert ports.history.wuji.removed == []
    else:
        assert not paths["web"].exists()
        assert ports.history.wuji.removed == [paths["web"]]
        _registration(team, git, paths, branches, ("app",))
        assert not team.wo_file("X").exists()
        assert json.loads(team.wo_file("X").with_suffix(".retired.json").read_text())["wo"] == "X"


@pytest.mark.parametrize("case, name, expected", [
    pytest.param("wrong-zone", "app:X", 5, id="wrong-zone"),
    pytest.param("bare-ambiguous", "X", 5, id="bare-ambiguous"),
    pytest.param("right-zone", "web:X", 0, id="right-zone"),
])
def test_wo_retire_exact_identity(namesakes, capsys, case, name, expected):
    ports, team, git, build = namesakes
    paths, branches = build("wo")
    original = team.wo_file("X").read_bytes()
    locks = _locks(team, paths)
    try:
        commands.cmd_wo_retire(team, SimpleNamespace(wo=name, force=False, reason=None), ports=ports)
        result = 0
    except SystemExit as error:
        result = error.code
    assert result == expected
    errors = capsys.readouterr().err
    if case != "right-zone":
        for zone in ("app", "web"):
            assert f"{zone}:X  {paths[zone]}" in errors
        _untouched(team, git, paths, branches, original, locks)
    else:
        assert not paths["web"].exists()
        _registration(team, git, paths, branches, ("app",))
        assert not team.wo_file("X").exists()
        assert json.loads(team.wo_file("X").with_suffix(".retired.json").read_text())["wo"] == "X"
