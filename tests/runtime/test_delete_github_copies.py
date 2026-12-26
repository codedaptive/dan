# codechi:test zit
from functools import partial
from io import StringIO

import pytest
from dan.model.process import Result
from dan.runtime.api_resume.branch_sweep import delete_github_copies


HEADS_CALL = ["git", "-C", "/repo", "push", "-q", "origin", "--delete", "wo/cli/x"]


@pytest.fixture
def setup(runtime_session):
    calls, messages, failing_refs = [], StringIO(), set()

    def push(job):
        calls.append(list(job.argv))
        return 0, Result(int(job.argv[-1] in failing_refs), stderr=b"fatal: denied")

    runtime_session.ports.proc.programs["git"] = push
    runtime_session.ports.stdout = lambda: messages
    return partial(delete_github_copies, runtime_session), calls, messages, failing_refs


@pytest.mark.parametrize("failing,gone,said", [
    ([], True, []),
    (["wo/cli/x"], False, ["  kept wo/cli/x on GitHub: deleting it there failed (fatal: denied)"]),
], ids=["deleted", "refused"])
def test_delete_github_copies(setup, failing, gone, said):
    delete, calls, messages, failing_refs = setup
    failing_refs.update(failing)
    assert delete("/repo", "wo/cli/x") is gone
    assert calls == [HEADS_CALL]
    assert messages.getvalue().splitlines() == said
