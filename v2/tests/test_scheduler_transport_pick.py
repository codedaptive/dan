import pytest

import codeteam2.transport as transport
from dan.fakes.terminals import FakeTerminals
from dan.seat.terminals_transport import TerminalsTransport
from dan.testing.scheduler_panes import FakeHerdr
from codeteam2.transport import pick_transport


@pytest.mark.parametrize("case", ["herdr default", "terminals"], ids=["herdr-default", "terminals"])
def test_pick_transport(case):
    panes = FakeHerdr({"orc": "idle"})
    sent = []
    terminals = None
    if case == "terminals":
        terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
        terminals.run("orc", "/work", ["bash", "x"], labels={"dan.team": "dan-2x", "dan.seat": "orc"})

    pick_transport(panes, "dan-2x", terminals).deliver("orc", "[codeteam] hello")

    if case == "herdr default":
        assert panes.prompts == [("orc", "[codeteam] hello")]
        assert sent == []
    else:
        assert sent == [("t1", "[codeteam] hello\r")]
        assert panes.prompts == []
        assert transport.TerminalsTransport is TerminalsTransport
