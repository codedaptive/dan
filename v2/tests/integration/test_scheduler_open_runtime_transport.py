# codechi:test zit

import pytest

from codeteam2.program import open_runtime
from dan.adapters.terminals import SocketTerminals
from dan.fakes.terminals import FakeTerminals
from dan.model.errors import Refused
from dan.team.team import Team
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_put_seat import put_seat


@pytest.mark.parametrize("case", ["no terminals", "terminals", "environment"])
def test_open_runtime_transport(tmp_path, team_inputs, monkeypatch, case):
    team = Team(*team_inputs(tmp_path, product="dan-2x"))
    seat = team.sessions()[0]
    panes = FakeHerdr({seat.agent: "idle"})
    sent = []
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    if case == "no terminals":
        monkeypatch.delenv("HC_SESSION", raising=False)
    else:
        monkeypatch.setenv("HC_SESSION", "fixture")
        monkeypatch.setenv("HC_SOCKET", str(tmp_path / "fixture.sock"))
    kwargs = {"terminals": terminals} if case == "terminals" else {}
    runtime = open_runtime(team, herdr=panes, store=FakeStore(), **kwargs)
    if case == "environment":
        assert isinstance(runtime.terminals, SocketTerminals)
        assert runtime.transport.terminals is runtime.terminals
        return
    if case == "no terminals":
        assert runtime.terminals is None
        with pytest.raises(Refused) as refused:
            runtime.transport.deliver(seat.agent, "[codeteam] hello")
        assert refused.value.code == "not_found"
        assert panes.prompts == []
        return
    assert runtime.terminals is terminals
    terminals.run("decoy", "/work", ["bash", "x"], labels={"dan.team": "dan-2x", "dan.seat": seat.agent})
    put_seat(runtime, seat, "staff")
    runtime.transport.deliver(seat.agent, "[codeteam] hello")
    assert sent == [("t2", "[codeteam] hello\r")]
    assert panes.prompts == []
