# codechi:test zut
import pytest
from dan.buildq.runner.slot_verdict import slot_verdict


@pytest.mark.parametrize("alive,silent,ran,expected", [
    pytest.param(True, 10, 100, "keep", id="live-recent"),
    pytest.param(False, 10, 100, "keep", id="no-child-recent"),
    pytest.param(True, 1200, 1200, "fault", id="live-silent"),
    pytest.param(False, 1200, 1200, "reap", id="no-child-silent"),
    pytest.param(False, 1199, 1200, "keep", id="no-child-before-silence"),
    pytest.param(True, 0, 5400, "end", id="live-at-wall"),
    pytest.param(False, 1200, 5400, "end", id="silent-at-wall"),
])
def test_slot_verdict(alive, silent, ran, expected):
    assert slot_verdict(alive, silent, ran, 1200, 5400) == expected
