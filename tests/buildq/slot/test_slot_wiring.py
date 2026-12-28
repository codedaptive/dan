# codechi:test zut
import os
import signal
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock


@pytest.mark.parametrize(
    "missing_uid",
    [
        pytest.param(True, id="no-getuid"),
        pytest.param(
            False,
            id="uid-on-read",
            marks=pytest.mark.skipif(not hasattr(os, "getuid"), reason="getuid unavailable"),
        ),
    ],
)
def test_local_slot(missing_uid, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[3] / "bin"))
    monkeypatch.delitem(sys.modules, "buildq.slot.wiring", raising=False)
    if missing_uid:
        monkeypatch.delattr(os, "getuid", raising=False)
    from buildq.slot.wiring import LocalSlot

    root = Path("slot-root")
    slot = LocalSlot(root)
    assert slot.root == root
    if not missing_uid:
        assert slot.uid == os.getuid()


@pytest.mark.parametrize("standin", [
    pytest.param(True, id="standin"),
    pytest.param(False, id="real", marks=pytest.mark.skipif(
        not all(hasattr(signal, name) for name in ("SIGHUP", "SIGUSR1", "SIGUSR2", "SIGQUIT")),
        reason="signals unavailable")),
])
def test_tool_signals(standin, monkeypatch):
    from dan.buildq.slot import platform_signals as platform

    if standin:
        monkeypatch.setattr(platform, "signal", SimpleNamespace(SIGTERM=15, SIGINT=2))
        expected = [15, 2]
    else:
        expected = [signal.SIGTERM, signal.SIGHUP, signal.SIGUSR1, signal.SIGUSR2, signal.SIGINT, signal.SIGQUIT]
    registered = []
    monkeypatch.setattr(signal, "signal", lambda number, handler: registered.append((number, handler)))
    monkeypatch.syspath_prepend(str(Path(__file__).parents[3] / "bin"))
    monkeypatch.delitem(sys.modules, "buildq.slot.wiring", raising=False)
    from buildq.slot.wiring import tool_signals

    forward = tool_signals(SimpleNamespace(clock=FakeClock()))
    assert [number for number, _ in registered] == expected
    assert all(handler == forward.receive for _, handler in registered)
