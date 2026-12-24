from itertools import chain, repeat
from unittest.mock import Mock

import pytest
from dan.model.errors import HerdrError
from dan.testing import scheduler as loop

from loop_support import (
    NOW,
    SCREEN_EMPTY,
    SCREEN_PERMISSION,
    SCREEN_PERMISSION_EDIT,
    SCREEN_PERMISSION_HIDDEN,
    FakeHerdr,
    FakeStore,
    FakeTeam,
    _jsonl,
    _record,
    make_runtime,
    owned,
)


@pytest.mark.parametrize("status,screen,reads,expected_count,expected_state", [
    pytest.param("working", SCREEN_PERMISSION, "fixed", 0, "queued", id="working-bash"),
    pytest.param("working", SCREEN_PERMISSION_EDIT, "fixed", 0, "queued", id="working-edit"),
    pytest.param("working", SCREEN_PERMISSION_HIDDEN, "fixed", 0, "queued", id="working-hidden-indexes"),
    pytest.param("working", SCREEN_EMPTY, "fixed", 1, "delivered", id="working-empty"),
    pytest.param("working", SCREEN_PERMISSION, "opens", 0, "queued", id="working-prompt-opens"),
    pytest.param("working", SCREEN_EMPTY, "error", 0, "queued", id="unreadable-working"),
    pytest.param("blocked", SCREEN_EMPTY, "error", 0, "queued", id="unreadable-blocked"),
    pytest.param("idle", SCREEN_EMPTY, "error", 1, "delivered", id="unreadable-idle"),
])
def test_delivery_into_screen(tmp_path, status, screen, reads, expected_count, expected_state):
    team = FakeTeam(tmp_path, ["a"])
    team.blocked_alert_min = 9999
    herdr = FakeHerdr({"a": status})
    herdr.births["a"] = 1000.0
    herdr.screen = screen
    if reads == "opens":
        herdr.agent_screen = Mock(side_effect=chain([SCREEN_EMPTY], repeat(screen)))
    elif reads == "error":
        herdr.agent_screen = Mock(side_effect=HerdrError("unreadable"))
    transcript = tmp_path / "s-a.jsonl"
    _jsonl(transcript, [
        _record("user", "2026-11-01T10:00:00Z", "previous request"),
        _record("assistant", "2026-11-01T10:00:02Z", [{"type": "text", "text": "done"}]),
        _record("system", "2026-11-01T10:00:03Z", subtype="turn_duration"),
    ])
    team.state = {"a": {"status": status, "sid": "s-a", "transcript": str(transcript),
                        "first_turn_seen": True}}
    owned(herdr, team.state, "a")
    store = FakeStore()
    mid = store.add("general", "Orc", "NOTE", "Coord-a", "a", "Please check this record")
    rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=store)
    if status == "blocked":
        rt.deliver(team.session("a"), mid, team.state)
    else:
        rt.tick()
    assert len(herdr.prompts) == expected_count
    assert store.get(mid)["state"] == expected_state
    if expected_count:
        assert herdr.prompts[0][0] == "a"
        assert "Please check this record" in herdr.prompts[0][1]


@pytest.mark.parametrize("text", [
    pytest.param(SCREEN_PERMISSION_HIDDEN, id="hidden-indexes-after-120s"),
])
def test_blocked_prompt_without_index_is_not_answered(tmp_path, monkeypatch, text):
    team = FakeTeam(tmp_path, ["a"])
    team.blocked_alert_min = 9999
    herdr = FakeHerdr({"a": "blocked"})
    herdr.births["a"] = NOW - 100
    herdr.screen = text
    team.state = {"a": {}}
    owned(herdr, team.state, "a")
    rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=FakeStore())
    clock = [NOW]
    monkeypatch.setattr(loop.clock, "now", lambda: clock[0])
    error = None
    try:
        for elapsed in (0, 119, 120, 200):
            clock[0] = NOW + elapsed
            rt.tick()
    except Exception as exc:
        error = exc
    assert error is None
    assert herdr.keys == []
