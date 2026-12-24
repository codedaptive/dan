# codechi:test zut
import pytest

from dan.model.pid_started import pid_started


@pytest.mark.parametrize("job, expected", [
    pytest.param({"kind": "slot", "submitted": 10.5, "started": 100.5}, 10.5, id="slot-submitted"),
    pytest.param({"kind": "run", "submitted": 10.5, "started": 100.5}, 101.5, id="run-started-with-slack"),
    pytest.param({"kind": "run", "started": 100.5, "fallback": True}, None, id="run-fallback"),
    pytest.param({"kind": "run", "started": 100.5, "fallback": True, "pid_stamp": 50.25}, 50.25, id="fallback-with-stamp"),
    pytest.param({"kind": "run", "fallback": True, "pid_stamp": True}, None, id="fallback-stamp-bool"),
    pytest.param({"kind": "run", "fallback": True, "pid_stamp": "bad"}, None, id="fallback-stamp-string"),
    pytest.param({"kind": "run", "fallback": True, "pid_stamp": []}, None, id="fallback-stamp-list"),
    pytest.param({"kind": "run", "submitted": 10.5}, None, id="run-no-started"),
    pytest.param({"kind": "run", "started": "bad"}, None, id="run-started-string"),
    pytest.param({"kind": "run", "started": True}, None, id="run-started-true"),
    pytest.param({"kind": "run", "started": False}, None, id="run-started-false"),
    pytest.param({"kind": "run", "started": []}, None, id="run-started-list"),
    pytest.param({"kind": "slot", "submitted": "bad"}, None, id="slot-submitted-string"),
    pytest.param({"kind": "slot", "submitted": True}, None, id="slot-submitted-true"),
    pytest.param({"kind": "slot", "submitted": False}, None, id="slot-submitted-false"),
    pytest.param({"kind": "slot", "submitted": []}, None, id="slot-submitted-list"),
])
def test_pid_started(job, expected):
    assert pid_started(job) == expected
