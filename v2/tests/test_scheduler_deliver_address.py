from dataclasses import replace

import pytest

from codeteam2.transport import pick_transport
from dan.fakes.terminals import FakeTerminals
from dan.scheduler.runtime import Runtime
from dan.scheduler.team_seat_record import TeamSeatRecord
from dan.team.team import Team
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_put_seat import put_seat
from loop_support import make_runtime


@pytest.mark.parametrize("case, expected", [
    pytest.param("no-run", "held", id="no-run"),
    pytest.param("no-run-no-terminals", "held", id="no-run-no-terminals"),
    pytest.param("ended", "held", id="ended-run"),
    pytest.param("no-terminals", "held", id="no-terminals"),
    pytest.param("started", "delivered", id="started"),
    pytest.param("blocked", "held", id="blocked"),
    pytest.param("no-turn", "queued", id="no-turn"),
])
def test_deliver_address(tmp_path, team_inputs, case, expected):
    team = Team(*team_inputs(tmp_path, lanes=["a"]))
    seat = team.session("a")
    panes = FakeHerdr({seat.agent: "idle"})
    panes.births[seat.agent] = 1000.0
    store, inputs = FakeStore(), []

    def on_input(address, text):
        inputs.append((address, text))
        if case == "started":
            terminals.report(address, "working")

    terminals = FakeTerminals(on_input=on_input)
    transport = pick_transport(panes, TeamSeatRecord(team), terminals)
    rt = make_runtime(team, log=lambda _: None, herdr=panes, store=store,
                      terminals=terminals, transport=transport)
    address = None
    if case.startswith("no-run"):
        team.update_state(seat.key, {"identity": panes.agent_identity(seat.agent)})
    else:
        address = put_seat(rt, seat, "a")
        terminals.report(address, "blocked" if case == "blocked" else "idle")
        if case == "ended":
            team.update_state(seat.key, {"ended_at": 1001.0})
    if case in ("no-terminals", "no-run-no-terminals"):
        transport = pick_transport(panes, TeamSeatRecord(team), None)
        rt = Runtime(team, replace(rt.ports, open_terminals=lambda _: None, transport=transport), log=lambda _: None)

    mids = [store.add("general", "Orc", "REQUEST", seat.display, seat.key, body)
            for body in ("first message", "second message")]
    st = team.load_state()
    rt.deliver(seat, mids, st)

    assert [store.get(mid)["state"] for mid in mids] == [expected, expected]
    assert panes.prompts == []
    if case in ("started", "no-turn"):
        assert len(inputs) == 1
        assert inputs[0][0] == address
        assert "first message" in inputs[0][1] and "second message" in inputs[0][1]
    else:
        assert inputs == []
    if case == "started":
        assert st[seat.key]["awaiting_turn"] is True
        assert st[seat.key]["last_mids"] == mids
        assert "sent_text" not in st[seat.key]
    if case == "blocked":
        assert [store.get(mid)["note"] for mid in mids] == ["blocked", "blocked"]
    if case == "no-turn":
        assert [store.get(mid)["attempts"] for mid in mids] == [1, 1]
        assert st[seat.key].get("awaiting_turn") is not True
