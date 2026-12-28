# codechi:test zut
import signal
from types import SimpleNamespace

import pytest
from dan.buildq.slot import platform_signals as platform
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.fakes.clock import FakeClock


@pytest.mark.parametrize("standin", [
    pytest.param(True, id="standin"),
    pytest.param(False, id="real", marks=pytest.mark.skipif(
        not all(hasattr(signal, name) for name in ("SIGHUP", "SIGUSR1", "SIGUSR2", "SIGQUIT")),
        reason="signals unavailable")),
])
def test_platform_signals(standin, monkeypatch):
    if standin:
        monkeypatch.setattr(platform, "signal", SimpleNamespace(SIGTERM=15, SIGINT=2))
        expected = [15, 2]
    else:
        expected = [signal.SIGTERM, signal.SIGHUP, signal.SIGUSR1, signal.SIGUSR2, signal.SIGINT, signal.SIGQUIT]
    assert platform.platform_signals("SIGTERM", "SIGHUP", "SIGUSR1", "SIGUSR2", "SIGINT", "SIGQUIT") == expected


def test_receive(monkeypatch):
    monkeypatch.delattr(signal, "SIGQUIT", raising=False)
    forward = ForwardSignals(SimpleNamespace(clock=FakeClock()))
    forward.receive(signal.SIGINT, None)
    assert forward.due == {signal.SIGINT: 2.0}
    assert forward.held == []
