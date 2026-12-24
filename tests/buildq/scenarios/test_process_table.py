# codechi:test zut
import pytest

from dan.buildq.process_table import process_table
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result


@pytest.mark.parametrize(
    "stdout, returncode",
    [
        pytest.param(b"300 200 00:00.00\n200 100 00:00.00\n100 1 00:00.00\n", 1, id="ps-failed-empty-table"),
        pytest.param(None, 0, id="no-ps-empty-table"),
        pytest.param(b"300 200 00:00.00\n200 100 00:00.00\n100 1 00:00.00\nmalformed\n", 0, id="malformed-empty-table"),
    ],
)
def test_process_table(stdout, returncode):
    proc = FakeProc(FakeClock())
    if stdout is not None:
        proc.programs["ps"] = lambda call: (0, Result(returncode, stdout))
    assert process_table(proc) == {}
