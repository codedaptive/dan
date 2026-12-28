# codechi:test zut
import pytest

from dan.model.terminal import Terminal
from dan.scheduler.own_terminal import own_terminal


@pytest.mark.parametrize("labels, state, expected", [
    pytest.param(None, None, False, id="none"),
    pytest.param({"dan.team": "demo", "dan.seat": "alice"}, "live", True, id="own-live"),
    pytest.param({"dan.team": "demo", "dan.seat": "alice"}, "finished", True, id="own-finished"),
    pytest.param({"dan.team": "demo", "dan.seat": "alice", "extra": "value"}, "live", True, id="own-extra"),
    pytest.param({"dan.team": "demo", "dan.seat": "bob"}, "live", False, id="other-seat"),
    pytest.param({"dan.team": "other", "dan.seat": "alice"}, "live", False, id="other-team"),
    pytest.param({}, "live", False, id="no-dan-labels"),
])
def test_own_terminal(labels, state, expected):
    terminal = None if labels is None else Terminal("t1", "seat", "/work", ("bash",), labels, state)
    assert own_terminal(terminal, "demo", "alice") is expected
