# codechi:test rit
from dataclasses import replace
from unittest.mock import Mock

import pytest

from dan.fakes.terminals import FakeTerminals
from dan.scheduler.runtime import Runtime
from dan.team.team import Team
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_put_seat import put_seat
from loop_support import SCREEN_EMPTY, SCREEN_TYPED, make_runtime


@pytest.mark.parametrize("case, expected", [
    pytest.param("no-run", "held", id="no-run"),
    pytest.param("no-run-no-terminals", "held", id="no-run-no-terminals"),
    pytest.param("ended", "held", id="ended-run"),
    pytest.param("no-terminals", "held", id="no-terminals"),
    pytest.param("started", "delivered", id="started"),
    pytest.param("blocked", "held", id="blocked"),
    pytest.param("no-turn", "queued", id="no-turn"),
    pytest.param("no-run-draft", "queued", id="herdr-draft"),
    pytest.param("slash-no-turn", "delivered", id="slash-no-turn"),
    pytest.param("slash-started", "delivered", id="slash-started"),
    pytest.param("slash-blocked", "held", id="slash-refused"),
])
def test_deliver_address(tmp_path, team_inputs, case, expected):
    team = Team(*team_inputs(tmp_path, lanes=["a"]))
    seat = team.session("a")
    panes = FakeHerdr({seat.agent: "idle"})
    panes.births[seat.agent] = 1000.0
    panes.screen = SCREEN_TYPED if case == "no-run-draft" else SCREEN_EMPTY
    store, inputs, seen, transport = FakeStore(), [], [], Mock()

    def on_input(address, text):
        inputs.append((address, text))
        seen.extend(store.get(mid)["state"] for mid in mids)
        if case.endswith("started"):
            terminals.report(address, "working")

    terminals = FakeTerminals(on_input=on_input)
    rt = make_runtime(team, log=lambda _: None, herdr=panes, store=store, terminals=terminals)
    address = None
    if case.startswith("no-run"):
        team.update_state(seat.key, {"identity": panes.agent_identity(seat.agent)})
    else:
        address = put_seat(rt, seat, "a")
        terminals.report(address, "blocked" if case.endswith("blocked") else "idle")
        if case == "ended":
            team.update_state(seat.key, {"ended_at": 1001.0})
    if case in ("no-terminals", "no-run-no-terminals"):
        rt = Runtime(team, replace(rt.ports, open_terminals=lambda _: None, transport=transport), log=lambda _: None)

    if case.startswith("slash"):
        mids = [store.add("runtime", "codeteam", "RUNTIME", seat.display, seat.key, "/clear")]
    else:
        mids = [store.add("general", "Orc", "REQUEST", seat.display, seat.key, body)
                for body in ("first message", "second message")]
    st = team.load_state()
    rt.deliver(seat, mids, st)

    assert [store.get(mid)["state"] for mid in mids] == [expected] * len(mids)
    assert panes.prompts == []
    if case in ("started", "no-turn"):
        assert len(inputs) == 1
        assert inputs[0][0] == address
        assert "first message" in inputs[0][1] and "second message" in inputs[0][1]
    elif case in ("slash-no-turn", "slash-started"):
        assert inputs == [(address, "/clear\r")]
    else:
        assert inputs == []
    if case in ("no-terminals", "no-run-no-terminals"):
        transport.deliver.assert_not_called()
    if case in ("no-run", "ended", "no-terminals", "no-run-no-terminals"):
        assert [store.get(mid)["note"] for mid in mids] == ["not_found", "not_found"]
    if case == "started":
        assert seen == ["queued", "queued"]
        assert st[seat.key]["awaiting_turn"] is True
        assert st[seat.key]["last_mids"] == mids
        assert "sent_text" not in st[seat.key]
        assert not st[seat.key].get("slash_sent")
    if case.endswith("blocked"):
        assert {store.get(mid)["note"] for mid in mids} == {"blocked"}
    if case in ("slash-no-turn", "slash-started"):
        assert store.get(mids[0])["attempts"] == 1
        assert st[seat.key]["awaiting_turn"] is (case == "slash-started")
        assert st[seat.key]["last_mids"] == mids
        assert st[seat.key]["slash_sent"] is True
        assert st[seat.key]["cleared_at"] == st[seat.key]["delivered_at"] == rt.clock.now()
    if case == "no-turn":
        assert [store.get(mid)["attempts"] for mid in mids] == [1, 1]
        assert st[seat.key].get("awaiting_turn") is not True
