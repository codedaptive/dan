import importlib
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def folder_sparse(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    return importlib.import_module("codeteam_jj_folder_sparse")


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "settings.toml"
    path.write_text("")
    return path


@pytest.mark.parametrize("jj_kind", ["absent", "file"])
def test_non_jj_folder_does_not_look_up_config_or_run(folder_sparse, tmp_path, jj_kind):
    if jj_kind == "file":
        (tmp_path / ".jj").touch()

    class NoConfigLookup(dict):
        def get(self, key, default=None):
            raise AssertionError("unexpected config lookup")

        def __contains__(self, key):
            raise AssertionError("unexpected config lookup")

        def __getitem__(self, key):
            raise AssertionError("unexpected config lookup")

    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    assert folder_sparse.jj_folder_sparse(tmp_path, NoConfigLookup(), run=run) is None
    assert calls == []


def test_jj_folder_returns_paths_and_uses_explicit_config(folder_sparse, tmp_path, config):
    (tmp_path / ".jj").mkdir()
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, 0, "src\n", "")

    assert folder_sparse.jj_folder_sparse(tmp_path, {"JJ_CONFIG": str(config)}, run=run) == ("src",)
    assert len(calls) == 1
    assert calls[0][1]["env"]["JJ_CONFIG"] == str(config)


def test_jj_folder_finds_config_via_manifest(folder_sparse, tmp_path):
    (tmp_path / ".jj").mkdir()
    team = tmp_path / "team"
    (team / "land").mkdir(parents=True)
    config = team / "land" / "jj-config.toml"
    config.write_text("")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'worktree_root = "{team}"\n')
    calls = []

    def run(argv, **kwargs):
        calls.append(kwargs)
        return subprocess.CompletedProcess(argv, 0, "docs/\n", "")

    assert folder_sparse.jj_folder_sparse(tmp_path, {"CODETEAM_MANIFEST": str(manifest)}, run=run) == ("docs",)
    assert len(calls) == 1
    assert calls[0]["env"]["JJ_CONFIG"] == str(config)


def test_jj_folder_missing_config_returns_none_without_running(folder_sparse, tmp_path):
    (tmp_path / ".jj").mkdir()
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    assert folder_sparse.jj_folder_sparse(tmp_path, {}, run=run) is None
    assert calls == []


def test_jj_folder_nonzero_exit_returns_none(folder_sparse, tmp_path, config):
    (tmp_path / ".jj").mkdir()
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 1, "", "failed")

    assert folder_sparse.jj_folder_sparse(tmp_path, {"JJ_CONFIG": str(config)}, run=run) is None
    assert len(calls) == 1


@pytest.mark.parametrize("failure", [
    subprocess.TimeoutExpired(cmd="jj", timeout=30),
    OSError("unavailable"),
    FileNotFoundError("missing jj"),
], ids=["timeout", "os-error", "file-not-found"])
def test_jj_folder_runner_exception_returns_none(folder_sparse, tmp_path, config, failure):
    (tmp_path / ".jj").mkdir()
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        raise failure

    assert folder_sparse.jj_folder_sparse(tmp_path, {"JJ_CONFIG": str(config)}, run=run) is None
    assert len(calls) == 1


def test_default_runner_has_30_second_deadline(folder_sparse, tmp_path, config, monkeypatch):
    (tmp_path / ".jj").mkdir()
    calls = []

    def run(argv, **kwargs):
        calls.append(kwargs)
        return subprocess.CompletedProcess(argv, 0, "src\n", "")

    monkeypatch.setattr(subprocess, "run", run)
    assert folder_sparse.jj_folder_sparse(tmp_path, {"JJ_CONFIG": str(config)}) == ("src",)
    assert len(calls) == 1
    assert calls[0]["timeout"] == 30
    assert folder_sparse.JJ_DEADLINE == 30
