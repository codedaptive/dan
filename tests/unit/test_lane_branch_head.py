# codechi:test zit
"""Read local branch heads. Missing names skip Git and unresolved refs return None."""
import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.integration.lane_branch_head import lane_branch_head


@pytest.mark.parametrize("branch,answer,expected", [
    pytest.param(None, None, None, id="no-branch"),
    pytest.param("", None, None, id="empty-branch"),
    pytest.param("wo/A/w", Result(0, b" abc123 \n"), "abc123", id="stripped-head"),
    pytest.param("wo/A/w", Result(1, b"stale\n"), None, id="rev-parse-fails"),
])
def test_lane_branch_head(tmp_path, branch, answer, expected):
    proc = FakeProc(FakeClock())
    proc.programs["git"] = lambda call: (0, answer)
    assert lane_branch_head(tmp_path, branch, proc=proc) == expected
    commands = [p.invocation.argv for p in proc.processes.values()]
    assert commands == ([] if answer is None else [
        ("git", "-C", str(tmp_path), "rev-parse", "-q", "--verify", "refs/heads/wo/A/w")])
