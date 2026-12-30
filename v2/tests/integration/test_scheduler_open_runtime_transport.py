# codechi:test zit

import sys
from unittest.mock import Mock

import pytest

from codeteam2.program import open_runtime
from dan.adapters.terminals import SocketTerminals
from dan.fakes.terminals import FakeTerminals
from dan.fakes.hc_core import FakeHcCore
from dan.team.team import Team
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_fake_herdr_app import fake_herdr_app
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_put_seat import put_seat


@pytest.mark.parametrize("case", ["terminals", "environment", "default-reader", "injected-reader"])
def test_open_runtime_transport(tmp_path, team_inputs, monkeypatch, case):
    team = Team(*team_inputs(tmp_path, product="dan-2x", env={"HOME": str(tmp_path)}))
    seat = team.sessions()[0]
    panes = FakeHerdr({seat.agent: "idle"})
    sent = []
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    monkeypatch.setenv("HC_SESSION", "fixture")
    monkeypatch.setenv("HC_SOCKET", str(tmp_path / "fixture.sock"))
    kwargs = {"terminals": terminals} if case != "environment" else {}
    if case == "injected-reader":
        reader = Mock()
        kwargs["turn_evidence"] = reader
    core = FakeHcCore()
    app = fake_herdr_app(team)
    runtime = open_runtime(team, herdr=panes, store=FakeStore(), hc_core=core, herdr_app=app, **kwargs)
    assert runtime.hc_core is core
    assert runtime.herdr_app is app
    if case == "default-reader":
        assert runtime.turn_evidence is not None
        assert runtime.turn_evidence is sys.modules["dan.transcripts.turn_evidence"].turn_evidence
        return
    if case == "injected-reader":
        assert runtime.turn_evidence is reader
        reader.assert_not_called()
        return
    if case == "environment":
        assert isinstance(runtime.terminals, SocketTerminals)
        assert runtime.transport.terminals is runtime.terminals
        return
    assert runtime.terminals is terminals
    terminals.run("decoy", "/work", ["bash", "x"], labels={"dan.team": "dan-2x", "dan.seat": seat.agent})
    put_seat(runtime, seat, "staff")
    runtime.transport.deliver(seat.agent, "[codeteam] hello")
    assert sent == [("t2", "[codeteam] hello\r")]
    assert panes.prompts == []
