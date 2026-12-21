# codechi:test zut
from signal import SIGKILL, SIGTERM
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.landing.landing.stop_g7 import stop_g7
from dan.model.errors import ProcessError


class _Proc:
    def __init__(self, pid, ends_on, children):
        self.ends_on = ends_on
        self.children = children
        self.signals = []
        self.births = {pid: ("1.000000",), **(children or {})}

    def pid_alive(self, pid, *, started=None):
        return pid in self.births

    def birth(self, pid):
        births = self.births[pid]
        if len(births) > 1:
            self.births[pid] = births[1:]
        return births[0]

    def descendants(self, pid):
        if self.children is None:
            raise ProcessError("cannot list descendants")
        return list(self.children)

    def signal(self, pid, sig, *, group=False):
        self.signals.append((pid, sig))
        if sig == self.ends_on.get(pid):
            del self.births[pid]


@pytest.mark.parametrize(
    "ends_on,birth,children,expected,signals",
    [
        pytest.param(
            {123: SIGTERM}, "1.000000", {}, True, [(123, SIGTERM)],
            id="exits-on-term",
        ),
        pytest.param(
            {123: SIGKILL}, "1.000000", {}, True, [(123, SIGTERM), (123, SIGKILL)],
            id="exits-on-kill",
        ),
        pytest.param(
            {}, "1.000000", {}, False, [(123, SIGTERM), (123, SIGKILL)],
            id="survives-kill",
        ),
        pytest.param(
            {123: SIGTERM}, "0.500000", {124: ("2.000000",)}, True, [],
            id="reused-root",
        ),
        pytest.param(
            {123: SIGTERM}, "1.000000", None, False, [],
            id="snapshot-fails",
        ),
        pytest.param(
            {123: SIGTERM, 124: SIGTERM}, "1.000000", {124: ("2.000000",)},
            True, [(124, SIGTERM), (123, SIGTERM)], id="child-exits-on-term",
        ),
        pytest.param(
            {123: SIGTERM}, "1.000000", {124: ("2.000000", "3.000000")},
            True, [(123, SIGTERM)], id="reused-child",
        ),
        pytest.param(
            {123: SIGTERM}, "1.000000", {124: (None,)}, False, [],
            id="unidentified-child",
        ),
    ],
)
def test_stop_g7(ends_on, birth, children, expected, signals):
    pid = 123
    proc = _Proc(pid, ends_on, children)
    ports = SimpleNamespace(proc=proc, clock=FakeClock())

    assert stop_g7(ports, pid, birth) is expected
    assert proc.signals == signals
