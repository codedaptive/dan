# codechi:test rit
"""Permission holds and refusal across real loop ticks (SPEC-permission-prompt-2026-11-30 §1)."""

import pytest
from dan.fakes.terminals import FakeTerminals
from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat

from loop_support import (
    NOW,
    SCREEN_EMPTY,
    SCREEN_PERMISSION,
    SCREEN_PERMISSION_NO_COMMAND,
    SCREEN_PERMISSION_THREE,
    FakeHerdr,
    FakeStore,
    FakeTeam,
    PermissionPromptPane,
    make_runtime,
)

COMMAND = "Remove the scratch folder | bash -c 'rm -rf /tmp/scratch' | Dangerous rm operation not ruled out"


@pytest.mark.parametrize("text, hold, prompt_since", [
    pytest.param(SCREEN_PERMISSION, "permission prompt", NOW, id="permission"),
    pytest.param(SCREEN_PERMISSION.replace("│", ""), "permission prompt", NOW, id="unbordered-permission"),
    pytest.param(SCREEN_EMPTY, None, None, id="empty"),
])
def test_screen_hold_permission_prompt(tmp_path, monkeypatch, text, hold, prompt_since):
    team = FakeTeam(tmp_path, ["a"])
    rt = make_runtime(team, log=lambda *_: None, herdr=FakeHerdr({"a": "blocked"}), store=FakeStore())
    rt.terminals.write(put_seat(rt, team.sessions()[0], "a"), text)
    st = team.load_state()
    monkeypatch.setattr(loop.clock, "now", lambda: NOW)
    assert rt.screen_hold(team.sessions()[0], st) == hold
    assert st["a"].get("prompt_since") == prompt_since


@pytest.mark.parametrize("text, mode, keys, command, again", [
    pytest.param(SCREEN_PERMISSION, "close", ["2"], COMMAND, True,
                 id="two-rows-digit-closes-and-second-prompt"),
    pytest.param(SCREEN_PERMISSION, "close", ["2"], COMMAND, "reasked",
                 id="reasked-without-empty-read"),
    pytest.param(SCREEN_PERMISSION, "select", ["2", "\r"],
                 COMMAND, False, id="two-rows-select-and-enter"),
    pytest.param(SCREEN_PERMISSION, "select-stays", ["2", "\r"],
                 COMMAND, "still-shown", id="confirmed-no-still-shown"),
    pytest.param(SCREEN_PERMISSION_THREE, "close", ["3"], COMMAND, False,
                 id="three-rows-no"),
    pytest.param(SCREEN_PERMISSION_NO_COMMAND, "close", ["2"], "could not be read", False,
                 id="unreadable-command"),
    pytest.param(SCREEN_PERMISSION, "unchanged", ["2"], COMMAND, False,
                 id="retry-until-dialog-gone"),
])
def test_tick_permission_prompt(tmp_path, monkeypatch, text, mode, keys, command, again):
    store = FakeStore()
    team = FakeTeam(tmp_path, ["a"])
    team.blocked_alert_min = 9999
    herdr = FakeHerdr({"a": "blocked"})
    pane, pressed = PermissionPromptPane(text, mode), []

    def on_input(to, key):
        pressed.append((to, key))
        terminals.write(to, pane.press({"\r": "enter"}.get(key, key)))

    terminals = FakeTerminals(on_input=on_input)
    rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=store, terminals=terminals)
    address = put_seat(rt, team.sessions()[0], "a")
    keys = [(address, key) for key in keys]
    terminals.report(address, "blocked", "permission")
    terminals.write(address, pane.screen())
    clock = [NOW]
    monkeypatch.setattr(loop.clock, "now", lambda: clock[0])
    rt.tick()
    assert pressed == []
    assert team.state["a"].get("prompt_since") == NOW
    clock[0] = NOW + 119
    rt.tick()
    assert pressed == []
    clock[0] = NOW + 120
    rt.tick()
    assert pressed == keys
    assert herdr.keys == []
    sent = list(pressed)
    if mode == "unchanged":
        assert team.state["a"].get("prompt_first_seen") == NOW
        assert store.pending("a") == []
        assert store.pending("orc") == []
        clock[0] = NOW + 200
        rt.tick()
        assert team.state["a"].get("prompt_since")
        assert team.state["a"].get("prompt_first_seen") == NOW
        assert pressed == keys
        assert store.pending("a") == []
        assert store.pending("orc") == []
        clock[0] = NOW + 240
        rt.tick()
        assert team.state["a"].get("prompt_since")
        assert team.state["a"].get("prompt_first_seen") == NOW
        assert pressed == keys * 2
        assert store.pending("a") == []
        assert store.pending("orc") == []
        terminals.write(address, SCREEN_EMPTY)
        clock[0] = NOW + 250
        rt.tick()
        assert not team.state["a"].get("prompt_first_seen")
        assert pressed == keys * 2
        assert store.pending("a") == []
        assert store.pending("orc") == []
        clock[0] = NOW + 300
        rt.tick()
        assert pressed == keys * 2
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
        assert pressed == sent
        clock[0] = NOW + 240
        rt.tick()
        assert pressed == sent + keys
        assert team.state["a"].get("prompt_first_seen") == NOW
        assert len(store.pending("a")) == len(store.pending("orc")) == 2
    elif again:
        if again is True:
            clock[0] = NOW + 200
            rt.tick()
        pane = PermissionPromptPane(text, "close")
        terminals.write(address, pane.screen())
        clock[0] = NOW + 300
        rt.tick()
        assert pressed == sent
        assert team.state["a"].get("prompt_first_seen") == NOW + 300
        clock[0] = NOW + 419
        rt.tick()
        assert pressed == sent
        clock[0] = NOW + 420
        rt.tick()
        assert pressed == keys * 2
        assert len(store.pending("a")) == len(store.pending("orc")) == 2
