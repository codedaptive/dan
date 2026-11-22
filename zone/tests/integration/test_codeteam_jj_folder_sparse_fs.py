"""ZITs: folder sparse calls real config discovery and codeteam_jj._jj/_run."""

import importlib
import os
import subprocess
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    for key in list(os.environ):
        monkeypatch.delenv(key)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")


@pytest.fixture
def folder_sparse(tmp_path):
    (tmp_path / ".jj").mkdir()
    try:
        yield importlib.import_module("codeteam_jj_folder_sparse")
    finally:
        for name in ("codeteam_jj_folder_sparse", "team_jj_config", "codeteam_jj"):
            sys.modules.pop(name, None)


@pytest.mark.parametrize("via_manifest,output,expected", [
    pytest.param(False, "src\n", ("src",), id="explicit-config"),
    pytest.param(True, "docs/\n", ("docs",), id="config-via-manifest"),
])
def test_default_runner_reads_paths_with_the_team_config_and_30_second_deadline(
        folder_sparse, tmp_path, monkeypatch, via_manifest, output, expected):
    config = tmp_path / "team" / "land" / "jj-config.toml"
    config.parent.mkdir(parents=True)
    config.write_text("")
    environ = {"JJ_CONFIG": str(config)}
    if via_manifest:
        (tmp_path / "team.toml").write_text(f'worktree_root = "{tmp_path / "team"}"\n')
        environ = {"CODETEAM_MANIFEST": str(tmp_path / "team.toml")}
    calls = []

    def run(argv, **kwargs):
        calls.append(kwargs)
        return subprocess.CompletedProcess(argv, 0, output, "")

    monkeypatch.setattr(subprocess, "run", run)
    assert folder_sparse.jj_folder_sparse(tmp_path, environ) == expected
    assert [(call["env"]["JJ_CONFIG"], call["timeout"]) for call in calls] == [(str(config), 30)]
    assert folder_sparse.JJ_DEADLINE == 30


@pytest.mark.parametrize("failure", [
    pytest.param(None, id="nonzero-exit"),
    pytest.param(subprocess.TimeoutExpired(cmd="jj", timeout=30), id="timeout"),
    pytest.param(OSError("unavailable"), id="os-error"),
    pytest.param(FileNotFoundError("missing jj"), id="file-not-found"),
])
def test_jj_folder_failure_returns_none(folder_sparse, tmp_path, failure):
    config = tmp_path / "settings.toml"
    config.write_text("")
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        if failure is not None:
            raise failure
        return subprocess.CompletedProcess(argv, 1, "", "failed")

    assert folder_sparse.jj_folder_sparse(tmp_path, {"JJ_CONFIG": str(config)}, run=run) is None
    assert len(calls) == 1
