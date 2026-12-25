# codechi:test zit

import pytest

from codeteam2.program import open_runtime
from dan.fakes.terminals import FakeTerminals
from dan.scheduler.run_record import record_start
from dan.team.team import Team
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr


@pytest.mark.parametrize("case", [pytest.param("herdr", id="herdr-default"),
                                  pytest.param("terminals", id="terminals")])
def test_open_runtime_transport(tmp_path, team_inputs, case):
    team = Team(*team_inputs(tmp_path, product="dan-2x"))
    session = next(session for session in team.sessions() if session.key == "orc")
    panes = FakeHerdr({session.agent: "idle"})
    sent = []
    terminals = None
    if case == "terminals":
        terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
        terminals.run("decoy", "/work", ["bash", "x"], labels={"dan.team": "dan-2x", "dan.seat": session.agent})
        terminals.run("recorded", "/work", ["bash", "x"])
        state = team.load_state()
        record_start(state.setdefault(session.key, {}), "t2", 10.0, "mail", None)
        team.save_state(state)

    runtime = open_runtime(team, herdr=panes, store=FakeStore(), terminals=terminals)
    runtime.transport.deliver(session.agent, "[codeteam] hello")

    if case == "herdr":
        assert panes.prompts == [("dan-2x-orc", "[codeteam] hello")]
    else:
        assert sent == [("t2", "[codeteam] hello\r")]
        assert panes.prompts == []
