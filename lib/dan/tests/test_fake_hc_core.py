# codechi:test zut
import pytest

from dan.fakes.hc_core import FakeHcCore
from dan.fakes.terminals import FakeTerminals


@pytest.mark.parametrize("calls,expected", [
    pytest.param([("ensure", "dan-a")], [True], id="ensure-absent"),
    pytest.param([("ensure", "dan-a"), ("ensure", "dan-a")], [True, False], id="ensure-running"),
    pytest.param([("ensure", "dan-a"), ("stop", "dan-a"), ("ensure", "dan-a")], [True, None, True],
                 id="ensure-after-stop"),
    pytest.param([("stop", "dan-a"), ("ensure", "dan-a")], [None, True], id="stop-absent"),
    pytest.param([("ensure", "dan-a"), ("ensure", "dan-b")], [True, True], id="sessions-independent"),
])
def test_fake_hc_core(calls, expected):
    core = FakeHcCore()
    assert [getattr(core, operation)(session) for operation, session in calls] == expected


def test_fake_hc_core_stop_ends_streams():
    terminals, other = FakeTerminals(), FakeTerminals()
    core = FakeHcCore({"dan-a": terminals, "dan-b": other})
    core.ensure("dan-a")
    core.ensure("dan-b")
    terminals.run("seat", "/tmp", ["agent"])
    stream, other_stream = terminals.events(), other.events()
    core.stop("dan-a")
    assert stream.ended is True
    assert other_stream.ended is False
