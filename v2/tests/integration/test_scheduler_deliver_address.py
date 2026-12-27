# codechi:test zit
from dataclasses import replace
from unittest.mock import Mock

import pytest

from dan.fakes.terminals import FakeTerminals
from dan.scheduler.record_end import record_end
from dan.scheduler.runtime import Runtime
from dan.team.team import Team
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_put_seat import put_seat
from loop_support import SCREEN_EMPTY, SCREEN_TYPED, make_runtime


@pytest.mark.parametrize("case, expected, attempt", [
    pytest.param("no-run", "held", 0, id="no-run"),
    pytest.param("no-run-no-terminals", "held", 0, id="no-run-no-terminals"),
    pytest.param("ended", "held", 0, id="ended-run"),
    pytest.param("no-terminals", "held", 0, id="no-terminals"),
    pytest.param("started", "delivered", 1, id="started"),
    pytest.param("blocked", "held", 0, id="blocked"),
    pytest.param("no-turn", "queued", 1, id="no-turn"),
    pytest.param("no-turn-redelivered", "queued", 2, id="no-turn-redelivered"),
    pytest.param("no-turn-new-address", "queued", 1, id="no-turn-new-address"),
    pytest.param("no-turn-interleaved", "queued", 2, id="no-turn-interleaved"),
    pytest.param("no-run-draft", "held", 0, id="herdr-draft"),
    pytest.param("slash-no-turn", "delivered", 1, id="slash-no-turn"),
    pytest.param("slash-started", "delivered", 1, id="slash-started"),
    pytest.param("slash-blocked", "held", 0, id="slash-refused"),
])
def test_deliver_address(tmp_path, team_inputs, case, expected, attempt):
    team = Team(*team_inputs(tmp_path, lanes=["a"], env={"HOME": str(tmp_path)}))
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
        bodies = ("first message",) if case == "no-turn-interleaved" else ("first message", "second message")
        mids = [store.add("general", "Orc", "REQUEST", seat.display, seat.key, body) for body in bodies]
    st = team.load_state()
    panes.agent_screen = Mock(wraps=panes.agent_screen)
    rt.deliver(seat, mids, st)
    if case == "no-turn-interleaved":
        mids.append(store.add("general", "Orc", "REQUEST", seat.display, seat.key, "second message"))
        rt.deliver(seat, [mids[1]], st)
        rt.deliver(seat, [mids[0]], st)
    if case in ("no-turn-redelivered", "no-turn-new-address"):
        if case == "no-turn-new-address":
            terminals.exit(address, 0)
            record_end(st[seat.key], 1001.0, 0)
            team.save_state(st)
            old_address = address
            assert inputs[0][0] == old_address
            address = put_seat(rt, seat, "b", reason="restart", previous_address=old_address)
            assert address != old_address
            terminals.report(address, "idle")
            st = team.load_state()
        rt.deliver(seat, mids, st)

    assert [store.get(mid)["state"] for mid in mids] == [expected] * len(mids)
    if case == "no-turn-interleaved":
        assert sorted(st[seat.key].get("deliveries", []), key=lambda entry: entry["mid"]) == [
            {"mid": mids[0], "address": address, "attempt": attempt},
            {"mid": mids[1], "address": address, "attempt": 1},
        ]
    else:
        expected_deliveries = [{"mid": mid, "address": address, "attempt": attempt} for mid in mids] if attempt else []
        assert st[seat.key].get("deliveries", []) == expected_deliveries
    assert panes.prompts == []
    if case == "no-turn-interleaved":
        assert len(inputs) == 3
        assert [item[0] for item in inputs] == [address, address, address]
        assert "first message" in inputs[0][1]
        assert "second message" in inputs[1][1]
        assert "first message" in inputs[2][1]
    elif case == "no-turn-new-address":
        assert [item[0] for item in inputs] == [old_address, address]
        assert all("first message" in text and "second message" in text for _, text in inputs)
    elif case == "started" or case.startswith("no-turn"):
        assert len(inputs) == attempt
        assert inputs[-1][0] == address
        assert all("first message" in text and "second message" in text for _, text in inputs)
    elif case in ("slash-no-turn", "slash-started"):
        assert inputs == [(address, "/clear\r")]
    else:
        assert inputs == []
    if case in ("no-terminals", "no-run-no-terminals"):
        transport.deliver.assert_not_called()
    if case in ("no-run", "no-run-draft", "ended", "no-terminals", "no-run-no-terminals"):
        assert [store.get(mid)["note"] for mid in mids] == ["not_found", "not_found"]
    if case.startswith("no-run") or case == "ended":
        panes.agent_screen.assert_not_called()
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
