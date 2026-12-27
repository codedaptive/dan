# codechi:test zut
import pytest

from dan.fakes.hc_core import FakeHcCore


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
