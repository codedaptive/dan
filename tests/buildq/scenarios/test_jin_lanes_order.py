# codechi:test zut
import pytest

from dan.buildq.runner.lane_order import lane_order
from dan.testing.buildq import job


@pytest.mark.parametrize("items,expected", [
    pytest.param([(1, False, "queued", True), (2, True, "queued", True)], ["1", "0"], id="front-before-older"),
    pytest.param([(2, True, "queued", True), (1, True, "queued", True)], ["1", "0"], id="fronts-oldest-first"),
    pytest.param([(1, False, "running", True), (2, False, "queued", False), (3, False, "queued", True)],
                 ["2"], id="excludes-running-and-non-lane"),
])
def test_lane_order(items, expected):
    jobs = [job(str(i), submitted=submitted, front=front, state=state, kind="slot", tool="ccjin",
                command=["ccjin", "prove" if lane else "other"]) for i, (submitted, front, state, lane) in enumerate(items)]
    assert [item["ticket"] for item in lane_order(jobs)] == expected
