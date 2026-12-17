# codechi:test zit
from functools import partial
from io import StringIO

import pytest
from dan.model.process import Result
from dan.runtime.api_resume.branch_sweep import delete_github_copies


HEADS_CALL = ["git", "-C", "/repo", "push", "-q", "origin", "--delete", "wo/cli/x"]
BACKUP_CALL = ["git", "-C", "/repo", "push", "-q", "origin", "--delete", "refs/backup/wo/cli/x"]


@pytest.fixture
def setup(runtime_session):
    calls, messages, failing_refs = [], StringIO(), set()

    def push(job):
        calls.append(list(job.argv))
        return 0, Result(int(job.argv[-1] in failing_refs), stderr=b"fatal: denied")

    runtime_session.ports.proc.programs["git"] = push
    runtime_session.ports.stdout = lambda: messages
    return partial(delete_github_copies, runtime_session), calls, messages, failing_refs


def test_neither_flag_makes_no_calls_or_messages(setup):
    delete, calls, messages, _ = setup
    assert delete("/repo", "wo/cli/x", False, False) == (False, False)
    assert calls == []
    assert messages.getvalue().splitlines() == []


def test_remote_only_succeeds(setup):
    delete, calls, messages, _ = setup
    assert delete("/repo", "wo/cli/x", True, False) == (True, False)
    assert calls == [HEADS_CALL]
    assert messages.getvalue().splitlines() == []


def test_backup_only_succeeds(setup):
    delete, calls, messages, _ = setup
    assert delete("/repo", "wo/cli/x", False, True) == (False, True)
    assert calls == [BACKUP_CALL]
    assert messages.getvalue().splitlines() == []


def test_both_succeed_in_order(setup):
    delete, calls, messages, _ = setup
    assert delete("/repo", "wo/cli/x", True, True) == (True, True)
    assert calls == [HEADS_CALL, BACKUP_CALL]
    assert messages.getvalue().splitlines() == []


def test_heads_failure_still_attempts_backup(setup):
    delete, calls, messages, failing_refs = setup
    failing_refs.add("wo/cli/x")
    assert delete("/repo", "wo/cli/x", True, True) == (False, True)
    assert calls == [HEADS_CALL, BACKUP_CALL]
    assert messages.getvalue().splitlines() == ["  kept wo/cli/x on GitHub: deleting it there failed (fatal: denied)"]


def test_backup_failure_keeps_backup(setup):
    delete, calls, messages, failing_refs = setup
    failing_refs.add("refs/backup/wo/cli/x")
    assert delete("/repo", "wo/cli/x", True, True) == (True, False)
    assert calls == [HEADS_CALL, BACKUP_CALL]
    assert messages.getvalue().splitlines() == [
        "  kept wo/cli/x on GitHub: deleting refs/backup/wo/cli/x there failed (fatal: denied)"
    ]


def test_both_fail_with_messages_in_order(setup):
    delete, calls, messages, failing_refs = setup
    failing_refs.update({"wo/cli/x", "refs/backup/wo/cli/x"})
    assert delete("/repo", "wo/cli/x", True, True) == (False, False)
    assert calls == [HEADS_CALL, BACKUP_CALL]
    assert messages.getvalue().splitlines() == [
        "  kept wo/cli/x on GitHub: deleting it there failed (fatal: denied)",
        "  kept wo/cli/x on GitHub: deleting refs/backup/wo/cli/x there failed (fatal: denied)",
    ]
