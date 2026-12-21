# codechi:test zut
import pytest

from dan.buildq.slot.runs_under import runs_under
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result


CHAIN = b"300 200 00:00.00\n200 100 00:00.00\n100 1 00:00.00\n"


@pytest.mark.parametrize(
    "stdout, returncode, pid, ancestor, expected",
    [
        pytest.param(CHAIN, 0, 300, 100, True, id="multi-hop-chain"),
        pytest.param(b"300 250 00:00.00\n100 1 00:00.00\n", 0, 300, 100, False, id="absent-parent"),
        pytest.param(b"", 0, 100, 100, True, id="pid-is-ancestor-empty-table"),
        pytest.param(b"", 0, 300, 100, False, id="empty-table-pid-not-ancestor"),
        pytest.param(CHAIN, 1, 300, 100, False, id="ps-failed-pid-not-ancestor"),
        pytest.param(None, 0, 300, 100, False, id="no-ps-pid-not-ancestor"),
        pytest.param(CHAIN + b"malformed\n", 0, 300, 100, False, id="malformed-pid-not-ancestor"),
        pytest.param(CHAIN, 0, 300, "100", False, id="ancestor-string"),
        pytest.param(CHAIN, 0, 300, 100.0, False, id="ancestor-float"),
        pytest.param(CHAIN, 0, 300, True, False, id="ancestor-bool"),
        pytest.param(CHAIN, 0, 300, 0, False, id="ancestor-zero"),
        pytest.param(CHAIN, 0, 300, -1, False, id="ancestor-negative"),
        pytest.param(b"300 200 00:00.00\n200 300 00:00.00\n", 0, 300, 100, False, id="parent-loop"),
    ],
)
def test_runs_under(stdout, returncode, pid, ancestor, expected):
    proc = FakeProc(FakeClock())
    if stdout is not None:
        proc.programs["ps"] = lambda call: (0, Result(returncode, stdout))
    assert runs_under(proc, pid, ancestor) is expected
