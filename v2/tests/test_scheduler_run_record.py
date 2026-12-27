# codechi:test zut
import pytest

from dan.scheduler.record_end import record_end
from dan.scheduler.record_start import record_start


@pytest.mark.parametrize(
    "state,expected",
    [
        pytest.param("empty", {"address": "t2", "started_at": 20.0, "previous_address": None,
                               "reason": "mail", "parent": "", "ended_at": None, "exit_code": None,
                               "deliveries": [], "delivered_count": None, "redelivered_count": None, "end_reason": None},
                     id="first-run"),
        pytest.param("live", {"address": "t1", "started_at": 10.0, "previous_address": None,
                              "reason": "mail", "parent": "", "ended_at": None, "exit_code": None,
                              "deliveries": [], "delivered_count": None, "redelivered_count": None, "end_reason": None},
                     id="refuse-live-run"),
        pytest.param("ended", {"address": "t2", "started_at": 20.0, "previous_address": "t1",
                               "reason": "restart", "parent": "", "ended_at": None, "exit_code": None,
                               "deliveries": [], "delivered_count": None, "redelivered_count": None, "end_reason": None},
                     id="start-after-ended"),
    ],
)
def test_record_start(state, expected):
    rec = {}
    if state != "empty":
        record_start(rec, "t1", 10.0, "mail", None)
    if state == "ended":
        record_end(rec, 15.0, None, end_reason="lost")
    if state == "live":
        with pytest.raises(ValueError):
            record_start(rec, "t2", 20.0, "mail", None)
    else:
        assert record_start(rec, "t2", 20.0, "restart" if state == "ended" else "mail",
                            "t1" if state == "ended" else None) is None
    assert rec == expected


@pytest.mark.parametrize(
    "ended_at,exit_code,end_reason,deliveries,expected",
    [
        pytest.param(20.0, 0, None, [], {"address": "t1", "started_at": 10.0, "previous_address": None,
                                  "reason": "mail", "parent": "", "ended_at": 20.0, "exit_code": 0,
                                  "delivered_count": 0, "redelivered_count": 0, "end_reason": None},
                     id="finished"),
        pytest.param(30.0, None, "lost", [], {"address": "t1", "started_at": 10.0, "previous_address": None,
                                     "reason": "mail", "parent": "", "ended_at": 30.0, "exit_code": None,
                                     "delivered_count": 0, "redelivered_count": 0, "end_reason": "lost"},
                     id="lost"),
        pytest.param(20.0, 0, None, [{"mid": 1, "address": "t1", "attempt": 1},
                               {"mid": 2, "address": "t1", "attempt": 3}],
                     {"address": "t1", "started_at": 10.0, "previous_address": None,
                      "reason": "mail", "parent": "", "ended_at": 20.0, "exit_code": 0,
                      "delivered_count": 2, "redelivered_count": 2, "end_reason": None},
                     id="entries-cleared-and-counted"),
    ],
)
def test_record_end(ended_at, exit_code, end_reason, deliveries, expected):
    rec = {}
    record_start(rec, "t1", 10.0, "mail", None)
    rec["deliveries"] = deliveries
    if end_reason is None:
        assert record_end(rec, ended_at, exit_code) is None
    else:
        assert record_end(rec, ended_at, exit_code, end_reason=end_reason) is None
    assert rec == expected
