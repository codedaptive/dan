# codechi:test zut
from types import SimpleNamespace

import pytest


@pytest.fixture
def setup():
    calls, warnings = [], []
    result = SimpleNamespace(returncode=0, stdout="a refs/backup/worktree-a\nb refs/backup/wo/cli/b\n")

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return result

    from dan.runtime.backups import Backups
    module = Backups(SimpleNamespace(run=run))
    module.warn = warnings.append
    result.stderr = "fatal: unavailable"
    return module, result, calls, warnings


def test_sweep_backups_non_landing_makes_no_git_call(setup):
    module, _, calls, _ = setup
    assert module.sweep_backups(SimpleNamespace(m={}), "/repo") == {}
    assert calls == []


def test_sweep_backups_reads_and_strips_backup_refs(setup):
    module, _, calls, _ = setup
    assert module.sweep_backups(SimpleNamespace(m={"land": {"enabled": True}}), "/repo") == {
        "worktree-a": "a", "wo/cli/b": "b",
    }
    assert calls == [(["git", "-C", "/repo", "ls-remote", "origin", "refs/backup/*"],
                      {"capture_output": True, "text": True})]


def test_sweep_backups_warns_and_returns_empty_on_failure(setup):
    module, result, _, warnings = setup
    result.returncode = 1
    assert module.sweep_backups(SimpleNamespace(m={"land": {"enabled": True}}), "/repo") == {}
    assert warnings == ["GitHub backups not read (fatal: unavailable); none deleted there"]
