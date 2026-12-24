# codechi:test zut
import pytest

from dan.model.job_alive import job_alive


@pytest.mark.parametrize("job, answer, match, expected, calls_expected", [
    pytest.param({"kind": "run", "pid": 123, "started": 100.5}, True, None, True, [(123, 101.5)], id="alive"),
    pytest.param({"kind": "run", "pid": 123, "started": 100.5}, False, None, False, [(123, 101.5)], id="dead-pid"),
    pytest.param({"kind": "run", "pid": 123, "started": 100.5}, True, 102.5, False, [(123, 101.5)], id="start-mismatch"),
    pytest.param({"kind": "run", "pid": 123, "fallback": True}, True, None, False, [], id="fallback-no-stamp"),
    pytest.param({"kind": "run", "pid": 123, "fallback": True, "pid_stamp": 50.25}, True, None, True, [(123, 50.25)], id="fallback-with-stamp"),
    pytest.param({"kind": "run", "started": 100.5}, True, None, False, [], id="no-pid"),
    pytest.param({"kind": "run", "pid": "123", "started": 100.5}, True, None, False, [], id="string-pid"),
    pytest.param({"kind": "run", "pid": True, "started": 100.5}, True, None, False, [], id="bool-pid"),
])
def test_job_alive(job, answer, match, expected, calls_expected):
    calls = []

    def pid_alive(pid, *, started):
        calls.append((pid, started))
        return answer and (match is None or started == match)

    assert job_alive(job, pid_alive) is expected
    assert calls == calls_expected
