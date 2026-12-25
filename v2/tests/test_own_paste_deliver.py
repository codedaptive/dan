# codechi:test rit
from unittest.mock import Mock, call

import pytest
from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat

from loop_support import (
    SCREEN_EMPTY,
    SCREEN_TYPED,
    FakeHerdr,
    FakeTeam,
    make_runtime,
    seed_owned,
)


@pytest.fixture
def scenario(tmp_path):
    team = FakeTeam(tmp_path, ["a"])
    herdr = FakeHerdr({"a": "idle"})
    herdr.events = Mock()
    herdr.events.attach_mock(Mock(wraps=herdr.agent_prompt), "prompt")
    herdr.events.attach_mock(Mock(wraps=herdr.agent_send_keys), "keys")
    herdr.agent_prompt, herdr.agent_send_keys = herdr.events.prompt, herdr.events.keys
    herdr.screen = SCREEN_EMPTY
    seed_owned(herdr, team)
    store = loop.FakeMailStore(loop.clock)
    rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=store)
    yield team, herdr, store, rt


@pytest.fixture
def sent_paste(scenario):
    team, herdr, store, rt = scenario
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a",
                    "first\nsecond\nthird\nfourth\nfifth\nto procio: Filed: xwtmnsvutltnrrpql")
    rt.deliver(team.session("a"), mid, team.state)
    assert store.get(mid)["state"] == "delivered"
    sent = herdr.prompts[0][1]
    paste = "[Pasted text #1 +5 lines]" + sent.rsplit("\n", 1)[-1]
    herdr.prompts.clear()
    herdr.events.reset_mock()
    return sent, paste


def test_deliver_records_sent_text(scenario):
    team, herdr, store, rt = scenario
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Please check this record")
    rt.deliver(team.session("a"), mid, team.state)
    assert store.get(mid)["state"] == "delivered"
    assert len(herdr.prompts) == 1
    assert team.state["a"].get("sent_text") == herdr.prompts[0][1]


@pytest.mark.parametrize("draft,identity,keys,state,typed", [
    pytest.param("paste", "owned", [("a", "enter")], "delivered", True, id="own-paste"),
    pytest.param("No, go back", "owned", [], "queued", False, id="person-draft"),
    pytest.param("paste", "refused", [], "held", False, id="identity-refused"),
    pytest.param("paste", "legacy", [("a", "enter")], "delivered", True, id="legacy-identity"),
])
def test_deliver_after_unsent_paste(scenario, sent_paste, draft, identity, keys, state, typed):
    team, herdr, store, rt = scenario
    _, paste = sent_paste
    herdr.screen = SCREEN_TYPED.replace("please also check the", paste if draft == "paste" else draft)
    if identity == "refused":
        herdr.births["a"] = 2000.0
    elif identity == "legacy":
        team.state["a"].pop("identity")
        team.state["a"].pop("identity_owed", None)
        team.state["a"]["starting_at"] = 1000.0
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "new mail for the session")
    rt.deliver(team.session("a"), mid, team.state)
    assert herdr.keys == keys
    assert store.get(mid)["state"] == state
    assert len(herdr.prompts) == int(typed)
    if typed:
        assert herdr.prompts[0][0] == "a"
        assert "new mail for the session" in herdr.prompts[0][1]
        assert herdr.events.mock_calls == [call.keys("a", "enter"), call.prompt("a", herdr.prompts[0][1])]
        assert not team.state["a"].get("draft_since")


def test_tick_resolves_own_paste(scenario, sent_paste):
    team, herdr, _, rt = scenario
    sent, paste = sent_paste
    team.state["a"].update(draft_since=1000.0, status="idle")
    rt.terminals.report(put_seat(rt, team.session("a"), "a"), "idle")
    herdr.screen = SCREEN_TYPED.replace("please also check the", paste)
    rt.tick()
    assert herdr.keys == [("a", "enter")]
    assert herdr.prompts == []
    assert team.state["a"].get("sent_text") == sent
    assert not team.state["a"].get("draft_since")


def test_screen_hold_keeps_own_paste_without_identity(scenario, sent_paste):
    team, herdr, _, rt = scenario
    sent, paste = sent_paste
    team.state["a"].pop("identity")
    team.state["a"].update(starting_at=2000.0, status="idle")
    herdr.screen = SCREEN_TYPED.replace("please also check the", paste)
    assert rt.screen_hold(team.session("a"), team.state) == "typing"
    assert herdr.keys == []
    assert team.state["a"].get("sent_text") == sent
    assert team.state["a"].get("draft_since")


@pytest.mark.parametrize("next_draft,keys,state,typed", [
    pytest.param("paste", [("a", "enter"), ("a", "enter")], "delivered", True, id="enter-retry"),
    pytest.param("empty", [("a", "enter")], "delivered", True, id="box-empty"),
    pytest.param("No, go back", [("a", "enter")], "queued", False, id="person-replaces-paste"),
])
def test_deliver_after_tick_enter(scenario, sent_paste, next_draft, keys, state, typed):
    team, herdr, store, rt = scenario
    sent, paste = sent_paste
    team.state["a"].update(draft_since=1000.0, status="idle")
    rt.terminals.report(put_seat(rt, team.session("a"), "a"), "idle")
    herdr.screen = SCREEN_TYPED.replace("please also check the", paste)
    rt.tick()
    assert herdr.keys == [("a", "enter")]
    assert team.state["a"].get("sent_text") == sent
    if next_draft == "empty":
        herdr.screen = SCREEN_EMPTY
        rt.screen_hold(team.session("a"), team.state)
        assert not team.state["a"].get("sent_text")
    else:
        herdr.screen = SCREEN_TYPED.replace("please also check the", paste if next_draft == "paste" else next_draft)
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "new mail for the session")
    rt.deliver(team.session("a"), mid, team.state)
    assert herdr.keys == keys
    assert store.get(mid)["state"] == state
    assert len(herdr.prompts) == int(typed)
    if typed:
        assert "new mail for the session" in herdr.prompts[0][1]
        assert team.state["a"].get("sent_text") == herdr.prompts[0][1]
    else:
        assert not team.state["a"].get("sent_text")


@pytest.mark.parametrize("reason,result", [
    pytest.param("asked", True, id="asked"),
    pytest.param("idle", False, id="idle"),
    pytest.param("sleep", False, id="sleep"),
])
def test_stop_resolves_own_paste(scenario, sent_paste, reason, result):
    team, herdr, _, rt = scenario
    _, paste = sent_paste
    team.state["a"].update(status="idle")
    address = put_seat(rt, team.session("a"), "a")
    rt.terminals.report(address, "idle")
    rt.terminals._input = herdr.events.terminal
    herdr.screen = SCREEN_TYPED.replace("please also check the", paste)
    assert rt.stop(team.session("a"), team.state, reason) is result
    assert herdr.events.mock_calls == ([call.keys("a", "enter"), call.terminal(address, "/exit\r")] if result else [])
