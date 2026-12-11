"""share/codeteam_jj.py against a fake runner and a fake lock: the argv and env of its calls, the results it reads,
and the names it keeps for callers (_run through _git, zit_lock, squash_recorded, the result dataclasses), and that
loading it starts no process.
Its helpers (load_jj, fake_lock and the fixtures configured_environment and jj) are loaded by the other codeteam_jj
tests."""

from contextlib import contextmanager
from dataclasses import FrozenInstanceError
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


def load_jj(name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "share" / "codeteam_jj.py"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    sys.modules[name] = module
    try:
        loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    return module


@pytest.fixture(autouse=True)
def configured_environment(monkeypatch):
    monkeypatch.setenv("CODETEAM_JJ_TEST_MARKER", "preserved")


@pytest.fixture
def jj():
    return load_jj("codeteam_jj_under_test")


class FakeRunner:
    def __init__(self, events=None, responses=None):
        self.events = events if events is not None else []
        self.responses = responses if responses is not None else {}

    def __call__(self, argv, **kwargs):
        self.events.append(("run", list(argv), kwargs))
        assert argv[0] == "/opt/homebrew/bin/git"
        assert kwargs == call_event(argv, kwargs["cwd"])[2]
        assert kwargs["env"]["CODETEAM_JJ_TEST_MARKER"] == "preserved"
        assert kwargs["env"] is not os.environ
        response = self.responses.get(tuple(argv[1:]), (0, "", ""))
        if isinstance(response, list):
            response = response.pop(0)
        code, stdout, stderr = response
        return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


def fake_lock(events, blocked=()):
    @contextmanager
    def lock(path):
        events.append(("enter", path))
        try:
            yield path.name not in blocked
        finally:
            events.append(("exit", path))
    return lock


def call_event(argv, cwd):
    # Every call gets a copy of the caller's environment, unchanged.
    return ("run", argv, {"cwd": str(cwd), "env": dict(os.environ),
                          "capture_output": True, "text": True, "stdin": subprocess.DEVNULL})


def git_event(cwd, *args):
    return call_event(["/opt/homebrew/bin/git", *args], cwd)


@pytest.mark.parametrize("inherited", [
    pytest.param(False, id="git-unset"),
    pytest.param(True, id="git-inherited"),
])
def test_config_home(jj, tmp_path, monkeypatch, inherited):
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

    jj._git(["status"], tmp_path, run=run)
    assert calls == [(["/opt/homebrew/bin/git", "status"], {"cwd": str(tmp_path), "env": expected_env, "capture_output": True,
                            "text": True, "stdin": subprocess.DEVNULL})]
    assert calls[0][1]["env"] is not os.environ


def test_missing_cwd_becomes_jj_error_naming_folder(jj, tmp_path):
    def missing(argv, **kwargs):
        raise FileNotFoundError("missing")

    with pytest.raises(jj.JjError) as error:
        jj._git(["status"], tmp_path / "missing", run=missing)
    assert "no folder" in str(error.value)
    assert str(tmp_path / "missing") in str(error.value)


def test_default_runner_is_resolved_at_call_time(jj, tmp_path, monkeypatch):
    fake = FakeRunner()
    monkeypatch.setattr(subprocess, "run", fake)
    assert jj._git(["status"], tmp_path, run=None).returncode == 0
    assert fake.events == [git_event(tmp_path, "status")]


def test_import_does_not_start_processes(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("process started during import")

    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(subprocess, "Popen", fail)
    assert load_jj("codeteam_jj_import_test").GIT == "/opt/homebrew/bin/git"


@pytest.fixture
def git_common(tmp_path, monkeypatch):
    def respond(returncode):
        def run(argv, **kwargs):
            assert argv[0] == "/opt/homebrew/bin/git" and "rev-parse" in argv
            # The common folder for every returncode: only the code's returncode check can keep it out.
            return SimpleNamespace(returncode=returncode, stdout=f"{tmp_path / 'common'}\n", stderr="")
        monkeypatch.setattr(subprocess, "run", run)
    return respond


@pytest.mark.parametrize("git_file,returncode,folder", [
    pytest.param(False, 0, ".git", id="git-folder"),
    pytest.param(True, 0, "common", id="worktree-common"),
    pytest.param(True, 128, None, id="worktree-git-fails"),
])
def test_zit_lock_quoted_path_and_exit_on_exception(jj, tmp_path, git_common, git_file, returncode, folder):
    git = tmp_path / ".git"
    git.write_text("gitdir: elsewhere\n") if git_file else git.mkdir()
    (tmp_path / "common").mkdir()
    git_common(returncode)
    events = []
    if folder is None:
        with pytest.raises(jj.JjError, match=f"^no git repository at {tmp_path}$"):
            with jj.zit_lock(tmp_path, "team/zone-a", lock=fake_lock(events)):
                pass
        assert events == []
        return
    with pytest.raises(RuntimeError, match="^body$"):
        with jj.zit_lock(tmp_path, "team/zone-a", lock=fake_lock(events)):
            events.append("body")
            raise RuntimeError("body")
    lock = tmp_path / folder / "codeteam-zit-team%2Fzone-a.lock"
    assert events == [("enter", lock), "body", ("exit", lock)]


@pytest.mark.parametrize("zone,filename", [pytest.param("zone/a", "codeteam-squash-zone%2Fa", id="worktree-squash")])
def test_zone_file_worktree_squash(jj, tmp_path, git_common, zone, filename):
    (tmp_path / ".git").write_text("gitdir: elsewhere\n")
    git_common(0)
    assert jj._zone_file(tmp_path, "codeteam-squash-", zone) == tmp_path / "common" / filename


def test_result_dataclasses_are_frozen_and_equal(jj):
    result = jj.JoinResult("conflicted", {"aaa111": ("a.py",)})
    assert result == jj.JoinResult(status="conflicted", conflicts={"aaa111": ("a.py",)})
    assert jj.Squash("change", "commit", True) == jj.Squash(change_id="change", commit_id="commit", conflicted=True)
    assert jj.MergeCheck(False, ("a.py",)) == jj.MergeCheck(clean=False, paths=("a.py",))
    for frozen, field, value in ((result, "status", "joined"), (jj.Squash("change", "commit", False), "conflicted", True),
                                 (jj.MergeCheck(True, ()), "clean", False)):
        with pytest.raises(FrozenInstanceError):
            setattr(frozen, field, value)


@pytest.mark.parametrize("zone,filename,record,expected", [
    pytest.param("zone/a", "codeteam-squash-zone%2Fa", "  nxrrlxty\n", "nxrrlxty", id="stripped-quoted-zone"),
    pytest.param("zone-a", "codeteam-squash-zone-a", None, None, id="missing"),
    pytest.param("zone-a", "codeteam-squash-zone-a", " \n\t", None, id="blank"),
    pytest.param("zone-a", "codeteam-squash-zone-a", "wujiid\n", "wujiid", id="ccwuji"),
])
def test_squash_recorded(jj, tmp_path, monkeypatch, zone, filename, record, expected):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / ".git").mkdir()
    if record is not None:
        (tmp_path / ".git" / filename).write_text(record)
    fake = FakeRunner()
    monkeypatch.setattr(subprocess, "run", fake)
    assert jj.squash_recorded(tmp_path, zone) == expected
    assert fake.events == []
