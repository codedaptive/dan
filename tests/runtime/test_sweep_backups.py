import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def setup(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "sweep_backups", ROOT / "bin" / "land_v55" / "session" / "sweep_backups.py"
    )
    module = importlib.util.module_from_spec(spec)
    calls, warnings = [], []
    result = SimpleNamespace(returncode=0, stdout="a refs/backup/worktree-a\nb refs/backup/wo/cli/b\n")

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return result

    module.host = SimpleNamespace(
        land_v55=lambda t: t.v55, subprocess=SimpleNamespace(run=run),
        warn=warnings.append, git_error_line=lambda r: "fatal: unavailable",
    )
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module, result, calls, warnings


def test_sweep_backups_v54_makes_no_git_call(setup):
    module, _, calls, _ = setup
    assert module.sweep_backups(SimpleNamespace(v55=False), "/repo") == {}
    assert calls == []


def test_sweep_backups_reads_and_strips_backup_refs(setup):
    module, _, calls, _ = setup
    assert module.sweep_backups(SimpleNamespace(v55=True), "/repo") == {
        "worktree-a": "a", "wo/cli/b": "b",
    }
    assert calls == [(["git", "-C", "/repo", "ls-remote", "origin", "refs/backup/*"],
                      {"capture_output": True, "text": True})]


def test_sweep_backups_warns_and_returns_empty_on_failure(setup):
    module, result, _, warnings = setup
    result.returncode = 1
    assert module.sweep_backups(SimpleNamespace(v55=True), "/repo") == {}
    assert warnings == ["GitHub backups not read (fatal: unavailable); none deleted there"]
