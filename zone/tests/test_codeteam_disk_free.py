# codechi:test zit
import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.model.errors import ProcessError

from dan.buildq.capacity import disk_free_gib


@pytest.mark.parametrize(
    ("returncode", "stdout", "error", "expected"),
    [
        pytest.param(0, "5368709120\n", None, 5.0, id="five-gib"),
        pytest.param(0, "1610612736\n", None, 1.5, id="fractional-gib"),
        pytest.param(1, "5368709120\n", None, None, id="nonzero-exit"),
        pytest.param(0, "Error: nope\n", None, None, id="garbage"),
        pytest.param(0, "", None, None, id="empty"),
        pytest.param(None, None, ProcessError("osascript unavailable"), None, id="port-failure"),
        pytest.param(None, None, FileNotFoundError(), None, id="missing"),
    ],
)
def test_disk_free_gib(returncode, stdout, error, expected):
    proc = FakeProc(FakeClock())

    def measure(invocation):
        if error:
            raise error
        return 0, Result(returncode, stdout.encode())

    proc.programs["osascript"] = measure
    result = disk_free_gib("/tmp", proc=proc)
    assert result == expected
    if expected is not None:
        assert isinstance(result, float)


def test_disk_free_gib_passes_hostile_path_as_argument():
    path = "/tmp/a'b\"c);$.exit(1)//x"
    proc = FakeProc(FakeClock())
    proc.programs["osascript"] = lambda invocation: (0, Result(0, b"5368709120\n"))
    assert disk_free_gib(path, proc=proc) == 5.0
    calls = [p.invocation.argv for p in proc.processes.values()]
    assert len(calls) == 1
    argv = calls[0]
    assert argv[0] == "osascript" or argv[0].endswith("/osascript")
    assert any(a == "-l" and b == "JavaScript" for a, b in zip(argv, argv[1:]))
    assert argv[-1] == path
    scripts = [arg for arg in argv if "NSURLVolumeAvailableCapacityForImportantUsageKey" in arg]
    assert scripts
    assert all(path not in script for script in scripts)
