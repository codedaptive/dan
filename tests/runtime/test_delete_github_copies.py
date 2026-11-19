import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
HEADS_CALL = (
    ["git", "-C", "/repo", "push", "-q", "origin", "--delete", "wo/cli/x"],
    {"capture_output": True, "text": True},
)
BACKUP_CALL = (
    ["git", "-C", "/repo", "push", "-q", "origin", "--delete", "refs/backup/wo/cli/x"],
    {"capture_output": True, "text": True},
)


@pytest.fixture
def setup(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "delete_github_copies",
        ROOT / "bin" / "land_v55" / "session" / "delete_github_copies.py",
    )
    module = importlib.util.module_from_spec(spec)
    calls, messages, failing_refs = [], [], set()

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(returncode=1 if argv[-1] in failing_refs else 0)

    module.host = SimpleNamespace(
        subprocess=SimpleNamespace(run=run),
        say_line=messages.append,
        git_error_line=lambda r: "fatal: denied",
    )
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module, calls, messages, failing_refs


def test_neither_flag_makes_no_calls_or_messages(setup):
    module, calls, messages, _ = setup
    assert module.delete_github_copies("/repo", "wo/cli/x", False, False) == (False, False)
    assert calls == []
    assert messages == []


def test_remote_only_succeeds(setup):
    module, calls, messages, _ = setup
    assert module.delete_github_copies("/repo", "wo/cli/x", True, False) == (True, False)
    assert calls == [HEADS_CALL]
    assert messages == []


def test_backup_only_succeeds(setup):
    module, calls, messages, _ = setup
    assert module.delete_github_copies("/repo", "wo/cli/x", False, True) == (False, True)
    assert calls == [BACKUP_CALL]
    assert messages == []


def test_both_succeed_in_order(setup):
    module, calls, messages, _ = setup
    assert module.delete_github_copies("/repo", "wo/cli/x", True, True) == (True, True)
    assert calls == [HEADS_CALL, BACKUP_CALL]
    assert messages == []


def test_heads_failure_still_attempts_backup(setup):
    module, calls, messages, failing_refs = setup
    failing_refs.add("wo/cli/x")
    assert module.delete_github_copies("/repo", "wo/cli/x", True, True) == (False, True)
    assert calls == [HEADS_CALL, BACKUP_CALL]
    assert messages == ["kept wo/cli/x on GitHub: deleting it there failed (fatal: denied)"]


def test_backup_failure_keeps_backup(setup):
    module, calls, messages, failing_refs = setup
    failing_refs.add("refs/backup/wo/cli/x")
    assert module.delete_github_copies("/repo", "wo/cli/x", True, True) == (True, False)
    assert calls == [HEADS_CALL, BACKUP_CALL]
    assert messages == [
        "kept wo/cli/x on GitHub: deleting refs/backup/wo/cli/x there failed (fatal: denied)"
    ]


def test_both_fail_with_messages_in_order(setup):
    module, calls, messages, failing_refs = setup
    failing_refs.update({"wo/cli/x", "refs/backup/wo/cli/x"})
    assert module.delete_github_copies("/repo", "wo/cli/x", True, True) == (False, False)
    assert calls == [HEADS_CALL, BACKUP_CALL]
    assert messages == [
        "kept wo/cli/x on GitHub: deleting it there failed (fatal: denied)",
        "kept wo/cli/x on GitHub: deleting refs/backup/wo/cli/x there failed (fatal: denied)",
    ]
