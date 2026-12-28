# codechi:test zut
import signal
from types import SimpleNamespace

from dan.buildq.slot.forward_signals import ForwardSignals
from dan.fakes.clock import FakeClock


def test_receive(monkeypatch):
    monkeypatch.delattr(signal, "SIGQUIT", raising=False)
    forward = ForwardSignals(SimpleNamespace(clock=FakeClock()))
    forward.receive(signal.SIGINT, None)
    assert forward.due == {signal.SIGINT: 2.0}
    assert forward.held == []
