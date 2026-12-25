# codechi:test rit
"""Permission holds and refusal across real loop ticks (SPEC-permission-prompt-2026-11-30 §1)."""

from pathlib import Path

import pytest
from dan.policy.permission_wait import PERMISSION_NO_S
from dan.testing import scheduler as loop
from dan.testing.scheduler_codex import seat_harness_stand_in

from loop_support import (
    NOW,
    SCREEN_EMPTY,
    SCREEN_PERMISSION,
    SCREEN_PERMISSION_NO_COMMAND,
    SCREEN_PERMISSION_THREE,
    SCREEN_TYPED,
    ExitDialogPane,
    FakeHerdr,
    FakeStore,
    FakeTeam,
    PermissionPromptPane,
    make_runtime,
    owned,
)


@pytest.mark.parametrize("text, prior, hold, draft, prompt_since", [
    pytest.param(SCREEN_PERMISSION, {}, "permission prompt", False, NOW, id="permission"),
    pytest.param(SCREEN_PERMISSION.replace("│", ""), {}, "permission prompt", False, NOW,
                 id="unbordered-permission"),
    pytest.param(SCREEN_TYPED, {}, "typing", True, None, id="draft"),
    pytest.param(SCREEN_EMPTY, {}, None, False, None, id="empty"),
    pytest.param(None, {"prompt_since": NOW - 500}, "unreadable", False, None,
                 id="unreadable-clears-prompt"),
    pytest.param(ExitDialogPane(1, "unchanged").screen(),
                 {"prompt_since": NOW - 500, "prompt_first_seen": NOW - 500},
                 "exit dialog", False, None, id="exit-dialog-clears-prompt"),
    pytest.param(SCREEN_PERMISSION, {"draft_since": NOW - 300, "draft_alerted": True},
                 "permission prompt", False, NOW, id="permission-clears-draft"),
])
def test_screen_hold_permission_prompt(tmp_path, monkeypatch, text, prior, hold, draft, prompt_since):
    store = FakeStore()
    team = FakeTeam(tmp_path, ["a"])
    herdr = FakeHerdr({"a": "blocked"})
    herdr.screen = text
    rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=store)
    st = {"a": dict(prior)}
    monkeypatch.setattr(loop.clock, "now", lambda: NOW)
    assert rt.screen_hold(team.sessions()[0], st) == hold
    assert bool(st["a"].get("draft_since")) is draft
    assert st["a"].get("prompt_since") == prompt_since
    if "prompt_first_seen" in prior:
        assert st["a"].get("prompt_first_seen") is None
    assert not st["a"].get("draft_alerted")


@pytest.mark.parametrize("text, mode, keys, command, again", [
    pytest.param(SCREEN_PERMISSION, "close", [("a", "2")], "bash -c 'rm -rf /tmp/scratch'", True,
                 id="two-rows-digit-closes-and-second-prompt"),
    pytest.param(SCREEN_PERMISSION, "close", [("a", "2")], "bash -c 'rm -rf /tmp/scratch'", "reasked",
                 id="reasked-without-empty-read"),
    pytest.param(SCREEN_PERMISSION, "select", [("a", "2"), ("a", "enter")],
                 "bash -c 'rm -rf /tmp/scratch'", False, id="two-rows-select-and-enter"),
    pytest.param(SCREEN_PERMISSION, "select-stays", [("a", "2"), ("a", "enter")],
                 "bash -c 'rm -rf /tmp/scratch'", "still-shown", id="confirmed-no-still-shown"),
    pytest.param(SCREEN_PERMISSION_THREE, "close", [("a", "3")], "bash -c 'rm -rf /tmp/scratch'", False,
                 id="three-rows-no"),
    pytest.param(SCREEN_PERMISSION_NO_COMMAND, "close", [("a", "2")], "could not be read", False,
                 id="unreadable-command"),
    pytest.param(SCREEN_PERMISSION, "unchanged", [("a", "2")], "bash -c 'rm -rf /tmp/scratch'", False,
                 id="retry-until-dialog-gone"),
])
def test_tick_permission_prompt(tmp_path, monkeypatch, text, mode, keys, command, again):
    store = FakeStore()
    team = FakeTeam(tmp_path, ["a"])
    team.blocked_alert_min = 9999
    herdr = FakeHerdr({"a": "blocked"})
    herdr.births["a"] = NOW - 100
    team.state = {"a": {}}
    owned(herdr, team.state, "a")
    herdr.pane = PermissionPromptPane(text, mode)
    herdr.screen = herdr.pane.screen()
    rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=store)
    rt.workspace = lambda create=True: "w1"
    clock = [NOW]
    monkeypatch.setattr(loop.clock, "now", lambda: clock[0])
    rt.tick()
    assert herdr.keys == []
    assert team.state["a"].get("prompt_since") == NOW
    assert not team.state["a"].get("draft_since")
    clock[0] = NOW + 119
    rt.tick()
    assert herdr.keys == []
    clock[0] = NOW + 120
    rt.tick()
    assert herdr.keys == keys
    assert ("a", "1") not in herdr.keys
    sent = list(herdr.keys)
    if mode == "unchanged":
        assert team.state["a"].get("prompt_first_seen") == NOW
        assert store.pending("a") == []
        assert store.pending("orc") == []
        clock[0] = NOW + 200
        rt.tick()
        assert team.state["a"].get("prompt_since")
        assert team.state["a"].get("prompt_first_seen") == NOW
        assert not team.state["a"].get("draft_since")
        assert herdr.keys == [("a", "2")]
        assert store.pending("a") == []
        assert store.pending("orc") == []
        clock[0] = NOW + 240
        rt.tick()
        assert team.state["a"].get("prompt_since")
        assert team.state["a"].get("prompt_first_seen") == NOW
        assert not team.state["a"].get("draft_since")
        assert herdr.keys == [("a", "2"), ("a", "2")]
        assert store.pending("a") == []
        assert store.pending("orc") == []
        herdr.screen = SCREEN_EMPTY
        clock[0] = NOW + 250
        rt.tick()
        assert not team.state["a"].get("prompt_first_seen")
        assert herdr.keys == [("a", "2"), ("a", "2")]
        assert store.pending("a") == []
        assert store.pending("orc") == []
        clock[0] = NOW + 300
        rt.tick()
        assert herdr.keys == [("a", "2"), ("a", "2")]
        assert store.pending("a") == []
        assert store.pending("orc") == []
        return
    session_mail, orc_mail = store.pending("a"), store.pending("orc")
    assert len(session_mail) == 1
    assert session_mail[0]["target"] == "a"
    assert session_mail[0]["body"] == (
        "codeteam refused a command that stopped at a permission prompt; write the steps into a script file "
        "and run it, no rm inside bash -c, heredocs, make -f - or quoted traps"
    )
    assert len(orc_mail) == 1
    assert orc_mail[0]["target"] == "orc"
    assert orc_mail[0]["recipient"] == "Orc-Fake"
    assert "Coord-a" in orc_mail[0]["body"]
    assert command in orc_mail[0]["body"]
    if again == "still-shown":
        clock[0] = NOW + 239
        rt.tick()
        assert herdr.keys == sent
        clock[0] = NOW + 240
        rt.tick()
        assert herdr.keys == sent + keys
        assert team.state["a"].get("prompt_first_seen") == NOW
        assert len(store.pending("a")) == len(store.pending("orc")) == 2
    elif again:
        if again is True:
            clock[0] = NOW + 200
            rt.tick()  # Observe the empty pane before the next question.
        herdr.pane = PermissionPromptPane(text, "close")
        herdr.screen = herdr.pane.screen()
        clock[0] = NOW + 300
        rt.tick()
        assert herdr.keys == sent
        assert team.state["a"].get("prompt_first_seen") == NOW + 300
        clock[0] = NOW + 419
        rt.tick()
        assert herdr.keys == sent
        clock[0] = NOW + 420
        rt.tick()
        assert herdr.keys == [("a", "2"), ("a", "2")]
        assert len(store.pending("a")) == len(store.pending("orc")) == 2


@pytest.mark.parametrize("interruption", [
    pytest.param("unreadable", id="unreadable"),
    pytest.param("exit-dialog", id="exit-dialog"),
])
def test_tick_permission_prompt_new_sighting(tmp_path, monkeypatch, interruption):
    team = FakeTeam(tmp_path, ["a"])
    team.blocked_alert_min = 9999
    herdr = FakeHerdr({"a": "blocked"})
    herdr.births["a"] = NOW - 100
    team.state = {"a": {}}
    owned(herdr, team.state, "a")
    herdr.pane = PermissionPromptPane(SCREEN_PERMISSION, "close")
    herdr.screen = herdr.pane.screen()
    rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=FakeStore())
    rt.workspace = lambda create=True: "w1"
    clock = [NOW]
    monkeypatch.setattr(loop.clock, "now", lambda: clock[0])
    rt.tick()
    assert herdr.keys == []
    clock[0] = NOW + 50
    herdr.pane = ExitDialogPane(1, "unchanged") if interruption == "exit-dialog" else None
    herdr.screen = herdr.pane.screen() if herdr.pane else None
    rt.tick()
    assert herdr.keys == []
    clock[0] = NOW + 100
    herdr.pane = PermissionPromptPane(SCREEN_PERMISSION, "close")
    herdr.screen = herdr.pane.screen()
    rt.tick()
    assert herdr.keys == []
    clock[0] = NOW + 219
    rt.tick()
    assert herdr.keys == []
    clock[0] = NOW + 220
    rt.tick()
    assert herdr.keys == [("a", "2")]


def test_screen_hold_codex_permission_new_sighting(scenario):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    panes = Path(__file__).parent / "fixtures" / "codex" / "panes"
    permission = (panes / "permission-prompt.txt").read_text()
    session = team.session("a")
    herdr.screen = permission
    assert rt.screen_hold(session, team.state) == "permission prompt"
    assert herdr.keys == []
    loop.clock.sleep(50)
    herdr.screen = (panes / "hook-trust-prompt.txt").read_text()
    assert rt.screen_hold(session, team.state) == "trust prompt"
    assert team.state["a"].get("prompt_since") is None
    assert team.state["a"].get("prompt_first_seen") is None
    assert herdr.keys == []
    loop.clock.sleep(50)
    herdr.screen = permission
    assert rt.screen_hold(session, team.state) == "permission prompt"
    assert herdr.keys == []
    loop.clock.sleep(PERMISSION_NO_S - 1)
    assert rt.screen_hold(session, team.state) == "permission prompt"
    assert herdr.keys == []
    loop.clock.sleep(1)
    assert rt.screen_hold(session, team.state) == "permission prompt"
    assert herdr.keys == [("a", "3")]
