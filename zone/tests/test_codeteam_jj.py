# codechi:test zit
"""History command, common directory and record contracts."""
import os
from functools import partial
from types import SimpleNamespace

import pytest
from dan.model.errors import JjError
from dan.paths.wuji import GIT
from dan.testing.wujiflow import observed_lock


@pytest.mark.parametrize("inherited", [
    pytest.param(False, id="git-unset"),
    pytest.param(True, id="git-inherited"),
])
def test_config_home(wire, tmp_path, monkeypatch, inherited):
    for key, value in (("GIT_CONFIG_GLOBAL", "caller-git.toml"), ("XDG_CONFIG_HOME", "/caller/config")):
        if inherited:
            monkeypatch.setenv(key, value)
        else:
            monkeypatch.delenv(key, raising=False)
    expected_env = dict(os.environ)
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    wire(run).git.report(["status"], tmp_path)
    assert calls == [([GIT, "status"], {"cwd": str(tmp_path), "env": expected_env, "stdin": b""})]
    assert calls[0][1]["env"] is not os.environ


def test_missing_cwd_becomes_jj_error_naming_folder(wire, tmp_path):
    def missing(argv, **kwargs):
        raise FileNotFoundError("missing")

    with pytest.raises(JjError) as error:
        wire(missing).git.report(["status"], tmp_path / "missing")
    assert "no folder" in str(error.value)
    assert str(tmp_path / "missing") in str(error.value)


def test_missing_binary_becomes_jj_error(wire, tmp_path):
    def missing(argv, **kwargs):
        raise FileNotFoundError("missing")

    with pytest.raises(JjError, match=f"{GIT} not found"):
        wire(missing).git.report(["--version"], tmp_path)


def test_program_resolves_runner_at_call_time(wire, tmp_path):
    flow = wire.flow
    calls = []

    def record(argv, **kwargs):
        calls.append((argv, kwargs["cwd"]))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    wire(record)
    assert flow.git.report(["status"], tmp_path).returncode == 0
    assert calls == [([GIT, "status"], str(tmp_path))]


def test_build_does_not_start_processes(wire):
    assert wire.proc.processes == {}
    assert wire.flow.git.executable == "/opt/homebrew/bin/git"


@pytest.fixture
def git_common(tmp_path, wire):
    def respond(returncode):
        def run(argv, **kwargs):
            assert argv[0] == "/opt/homebrew/bin/git" and "rev-parse" in argv
            # The common folder for every returncode: only the code's returncode check can keep it out.
            return SimpleNamespace(returncode=returncode, stdout=f"{tmp_path / 'common'}\n", stderr="")
        wire(run)
    return respond


@pytest.mark.parametrize("git_file,returncode,folder", [
    pytest.param(False, 0, ".git", id="git-folder"),
    pytest.param(True, 0, "common", id="worktree-common"),
    pytest.param(True, 128, None, id="worktree-git-fails"),
])
def test_zit_lock_quoted_path_and_exit_on_exception(wire, tmp_path, git_common, git_file, returncode, folder):
    git = tmp_path / ".git"
    wire.files.write_text(git, "gitdir: elsewhere\n") if git_file else wire.files.ensure_folder(git)
    wire.files.ensure_folder(tmp_path / "common")
    git_common(returncode)
    events = []
    if folder is None:
        with pytest.raises(JjError, match=f"^no git repository at {tmp_path}$"):
            with wire.flow.zit_lock(tmp_path, "team/zone-a", lock=partial(observed_lock, events)):
                pass
        assert events == []
        return
    with pytest.raises(RuntimeError, match="^body$"):
        with wire.flow.zit_lock(tmp_path, "team/zone-a", lock=partial(observed_lock, events)):
            events.append("body")
            raise RuntimeError("body")
    lock = tmp_path / folder / "codeteam-zit-team%2Fzone-a.lock"
    assert events == [("enter", lock), "body", ("exit", lock)]


@pytest.mark.parametrize("zone,filename", [pytest.param("zone/a", "codeteam-squash-zone%2Fa", id="worktree-squash")])
def test_zone_file_worktree_squash(wire, tmp_path, git_common, zone, filename):
    wire.files.write_text(tmp_path / ".git", "gitdir: elsewhere\n")
    git_common(0)
    assert wire.flow.zone_file(tmp_path, "codeteam-squash-", zone) == tmp_path / "common" / filename


@pytest.mark.parametrize("zone,filename,record,expected", [
    pytest.param("zone/a", "codeteam-squash-zone%2Fa", "  nxrrlxty\n", "nxrrlxty", id="stripped-quoted-zone"),
    pytest.param("zone-a", "codeteam-squash-zone-a", None, None, id="missing"),
    pytest.param("zone-a", "codeteam-squash-zone-a", " \n\t", None, id="blank"),
    pytest.param("zone-a", "codeteam-squash-zone-a", "wujiid\n", "wujiid", id="ccwuji"),
])
def test_squash_recorded(wire, tmp_path, monkeypatch, zone, filename, record, expected):
    manifest = tmp_path / "team.toml"
    wire.files.write_text(manifest, '[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    wire.files.ensure_folder(tmp_path / ".git")
    if record is not None:
        wire.files.write_text(tmp_path / ".git" / filename, record)
    assert wire.flow.squash_recorded(tmp_path, zone) == expected
    assert wire.proc.processes == {}
