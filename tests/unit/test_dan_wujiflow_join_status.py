# codechi:test zut
import pytest

from dan.model.history import JoinResult
from dan.wujiflow.join_status import join_status

NO_OP_LINE = ("joined: refs/heads/zone/core stays at 3333333333333333333333333333333333333333: the request has no "
              "commits of its own; refs/heads/req/core/fix-1 moved from 2222222222222222222222222222222222222222 to "
              "3333333333333333333333333333333333333333 and the folder moved with it")


@pytest.mark.parametrize(
    ("answer", "status", "outcome", "message"),
    [
        pytest.param({"verb": "join", "ok": True, "exit": 0, "outcome": "joined", "lines": [NO_OP_LINE],
                      "zone_ref": "refs/heads/zone/core", "from": "3" * 40, "to": "3" * 40,
                      "request_from": "2" * 40, "next": "wait for the zone's tests"},
                     "not-joined", "joined", NO_OP_LINE, id="no-op-with"),
        pytest.param({"verb": "join", "ok": True, "exit": 0, "outcome": "parked",
                      "lines": ["parked: r1 waits", "nothing moved"]},
                     "not-joined", "parked", "parked: r1 waits\nnothing moved", id="unknown-ok-outcome"),
    ],
)
def test_join_status(answer, status, outcome, message):
    result = join_status(answer, None)
    assert result == JoinResult(status, {})
    assert (result.outcome, result.message) == (outcome, message)
