# codechi:test zut
import pytest

from dan.scheduler.run_record import record_end, record_start


@pytest.mark.parametrize(
    "state,expected",
    [
        pytest.param("empty", {"address": "t2", "started_at": 20.0, "previous_address": None,
                               "reason": "mail", "parent": "", "ended_at": None, "exit_code": None},
                     id="first-run"),
        pytest.param("live", {"address": "t1", "started_at": 10.0, "previous_address": None,
                              "reason": "mail", "parent": "", "ended_at": None, "exit_code": None},
                     id="refuse-live-run"),
        pytest.param("ended", {"address": "t2", "started_at": 20.0, "previous_address": "t1",
                               "reason": "restart", "parent": "", "ended_at": None, "exit_code": None},
                     id="start-after-ended"),
    ],
)
def test_record_start(state, expected):
    rec = {}
    if state != "empty":
        record_start(rec, "t1", 10.0, "mail", None)
    if state == "ended":
        record_end(rec, 15.0, 0)
    if state == "live":
        with pytest.raises(ValueError):
            record_start(rec, "t2", 20.0, "mail", None)
    else:
        assert record_start(rec, "t2", 20.0, "restart" if state == "ended" else "mail",
                            "t1" if state == "ended" else None) is None
    assert rec == expected


@pytest.mark.parametrize(
    "ended_at,exit_code,expected",
    [
        pytest.param(20.0, 0, {"address": "t1", "started_at": 10.0, "previous_address": None,
                              "reason": "mail", "parent": "", "ended_at": 20.0, "exit_code": 0},
                     id="finished"),
        pytest.param(30.0, None, {"address": "t1", "started_at": 10.0, "previous_address": None,
                                 "reason": "mail", "parent": "", "ended_at": 30.0, "exit_code": None},
                     id="lost"),
    ],
)
def test_record_end(ended_at, exit_code, expected):
    rec = {}
    record_start(rec, "t1", 10.0, "mail", None)
    assert record_end(rec, ended_at, exit_code) is None
    assert rec == expected
