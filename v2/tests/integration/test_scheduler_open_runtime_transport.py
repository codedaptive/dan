# codechi:test zit

import pytest

from codeteam2.program import open_runtime
from dan.fakes.terminals import FakeTerminals
from dan.team.team import Team
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr


@pytest.mark.parametrize("case", ["herdr default", "terminals"], ids=["herdr-default", "terminals"])
def test_open_runtime_transport(tmp_path, team_inputs, case):
    panes = FakeHerdr({"orc": "idle"})
    sent = []
    terminals = None
    if case == "terminals":
        terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
        terminals.run("orc", "/work", ["bash", "x"], labels={"dan.team": "dan-2x", "dan.seat": "orc"})

    runtime = open_runtime(Team(*team_inputs(tmp_path, product="dan-2x")),
                           herdr=panes, store=FakeStore(), terminals=terminals)
    runtime.transport.deliver("orc", "[codeteam] hello")

    if case == "herdr default":
        assert panes.prompts == [("orc", "[codeteam] hello")]
    else:
        assert sent == [("t1", "[codeteam] hello\r")]
        assert panes.prompts == []
