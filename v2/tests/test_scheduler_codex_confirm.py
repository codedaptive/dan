# codechi:test zit
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.model.errors import HerdrError, Refused
from dan.paths.fault_log import fault_log_path
from dan.scheduler.constants import STOP_GRACE_S
from dan.testing.scheduler_codex import seat_harness_stand_in


PANES = Path(__file__).parent / "fixtures" / "codex" / "panes"


@pytest.mark.parametrize("reason,age", [
    pytest.param("asked", STOP_GRACE_S + 1, id="asked-old-trust"),
    pytest.param("sleep", 1, id="sleep-recent-trust"),
])
def test_confirm_exit_codex(scenario, reason, age):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    session = team.session("a")
    now = rt.clock.now()
    stopping_at = now - age
    team.state["a"].update(stop_reason=reason, stopping_at=stopping_at, exit_confirmed=False,
                           state_since=now - 120)
    herdr.screen = (PANES / "hook-trust-prompt.txt").read_text()
    rt.confirm_exit(session, team.state)
    rt.confirm_exit(session, team.state)
    assert herdr.keys == []
    assert herdr.key_groups == []
    assert team.state["a"]["stopping_at"] == stopping_at
    assert team.state["a"]["exit_confirmed"] is False
    path = fault_log_path(rt.ports.child_env()["HOME"])
    assert rt.files.exists(path)
    lines = rt.files.read_text(path).splitlines()
    assert len(lines) == 1
    fault = parse_fault_line(lines[0])
    assert fault is not None
    assert fault.reason == "codex-trust-prompt"


@pytest.mark.parametrize("harness,reason,selected,keys", [
    pytest.param("codex", "asked", "1", ["1", "enter"], id="codex-exit"),
    pytest.param("codex", "asked", "3", ["1", "esc"], id="codex-exit-close"),
    pytest.param("codex", "sleep", "3", ["3", "enter"], id="codex-stay"),
    pytest.param("codex", "sleep", "1", ["3", "esc"], id="codex-stay-close"),
    pytest.param("agy", "asked", "1", ["1", "enter"], id="agy-exit"),
    pytest.param("grok", "sleep", "3", ["3", "enter"], id="grok-stay"),
    pytest.param("claude_code", "asked", "1", ["1", "enter"], id="claude-exit"),
    pytest.param("claude_code", "sleep", "3", ["3", "enter"], id="claude-stay"),
])
def test_confirm_exit_dialog_transport(scenario, harness, reason, selected, keys):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": harness})
    team.state["a"].update(stop_reason=reason, stopping_at=rt.clock.now() - 1,
                           exit_confirmed=False, state_since=rt.clock.now() - 120)
    dialog = ("Background work is running\nThe following will stop when you exit:\n"
              "  ❯ 1. Exit and stop tasks\n    2. Move to background and exit\n"
              "    3. Stay\nEnter to confirm · Esc to cancel\n")
    herdr.screen = dialog
    if selected == "3":
        herdr.reads = [dialog, dialog.replace("❯ 1.", "  1.").replace("  3. Stay", "❯ 3. Stay")]
    session = team.session("a")
    rt.confirm_exit(session, team.state)
    target = "a" if harness == "claude_code" else "p-a"
    group = "agent" if harness == "claude_code" else "pane"
    assert herdr.keys == [(target, key) for key in keys]
    assert herdr.key_groups == [group] * len(keys)


@pytest.mark.parametrize("error", [
    pytest.param(HerdrError("agent_not_ready"), id="herdr"),
    pytest.param(Refused("agent_not_ready"), id="transport"),
])
def test_asked_stop_answers_visible_dialog_during_deadline(scenario, error):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    team.state["a"]["status"] = "idle"
    herdr.screen = (PANES / "idle-startup.txt").read_text()
    herdr.agent_type = Mock(side_effect=error)
    session = team.session("a")
    assert rt.stop(session, team.state, "idle") is False
    rt.clock.sleep(1)
    herdr.screen = ("Background work is running\nThe following will stop when you exit:\n"
                    "  ❯ 1. Exit and stop tasks\n    2. Move to background and exit\n"
                    "    3. Stay\nEnter to confirm · Esc to cancel\n")
    assert rt.stop(session, team.state, "asked") is True
    assert herdr.keys == [("p-a", "1"), ("p-a", "enter")]
    assert herdr.key_groups == ["pane", "pane"]
    herdr.screen = "❯ ⏺ main\n  ◯ request-lead  lead   4h\n"
    rt.clock.sleep(28)
    assert rt.screen_hold(session, team.state, esc_ok=True) == "task list"
    assert herdr.keys == [("p-a", "1"), ("p-a", "enter")]
    rt.clock.sleep(1)
    assert rt.screen_hold(session, team.state, esc_ok=True) == "task list"
    assert herdr.keys == [("p-a", "1"), ("p-a", "enter"), ("p-a", "esc")]


@pytest.mark.parametrize("harness,error", [
    pytest.param("codex", None, id="codex"),
    pytest.param("agy", None, id="agy"),
    pytest.param("grok", None, id="grok"),
    pytest.param("claude_code", None, id="claude"),
    pytest.param("codex", HerdrError("agent_not_ready"), id="herdr-refusal"),
    pytest.param("codex", Refused("agent_not_ready"), id="transport-refusal"),
])
def test_screen_hold_task_list_transport(scenario, harness, error):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": harness})
    herdr.screen = "❯ ⏺ main\n  ◯ request-lead  lead   4h\n"
    if error:
        herdr.agent_send_keys = Mock(side_effect=error)
    session = team.session("a")
    assert rt.screen_hold(session, team.state, esc_ok=True) == "task list"
    if error:
        logs = rt.log.call_count
        assert rt.screen_hold(session, team.state, esc_ok=True) == "task list"
        assert herdr.agent_send_keys.call_count == 1
        assert rt.log.call_count == logs
    else:
        target = "a" if harness == "claude_code" else "p-a"
        group = "agent" if harness == "claude_code" else "pane"
        assert herdr.keys == [(target, "esc")]
        assert herdr.key_groups == [group]


@pytest.mark.parametrize("reason,error", [
    pytest.param("asked", HerdrError("agent_not_ready"), id="forced-herdr"),
    pytest.param("sleep", HerdrError("agent_not_ready"), id="stay-herdr"),
    pytest.param("asked", Refused("agent_not_ready"), id="forced-transport"),
    pytest.param("sleep", Refused("agent_not_ready"), id="stay-transport"),
])
def test_confirm_exit_dialog_refusal_does_not_retry(scenario, reason, error):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    team.state["a"].update(stop_reason=reason, stopping_at=rt.clock.now() - 1,
                           exit_confirmed=False, state_since=rt.clock.now() - 120)
    herdr.screen = ("Background work is running\nThe following will stop when you exit:\n"
                    "  ❯ 1. Exit and stop tasks\n    2. Move to background and exit\n"
                    "    3. Stay\nEnter to confirm · Esc to cancel\n")
    herdr.agent_send_keys = Mock(side_effect=error)
    session = team.session("a")
    rt.confirm_exit(session, team.state)
    if reason == "asked":
        team.state["a"].update(stopping_at=rt.clock.now(), exit_confirmed=False)
    rt.clock.sleep(29)
    rt.confirm_exit(session, team.state)
    assert herdr.agent_send_keys.call_count == 1
    rt.clock.sleep(1)
    rt.confirm_exit(session, team.state)
    assert herdr.agent_send_keys.call_count == 2
    assert sum("agent_not_ready" in str(call) for call in rt.log.call_args_list) == 1


@pytest.mark.parametrize("closing,error", [
    pytest.param("enter", HerdrError("agent_not_ready"), id="stay-enter-herdr"),
    pytest.param("esc", HerdrError("agent_not_ready"), id="stay-esc-herdr"),
    pytest.param("enter", Refused("agent_not_ready"), id="stay-enter-transport"),
    pytest.param("esc", Refused("agent_not_ready"), id="stay-esc-transport"),
])
def test_confirm_exit_stay_closing_key_retries(scenario, closing, error):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    team.state["a"].update(stop_reason="sleep", stopping_at=rt.clock.now() - 1,
                           exit_confirmed=False, state_since=rt.clock.now() - 120)
    dialog = ("Background work is running\nThe following will stop when you exit:\n"
              "  ❯ 1. Exit and stop tasks\n    2. Move to background and exit\n"
              "    3. Stay\nEnter to confirm · Esc to cancel\n")
    selected = dialog.replace("❯ 1.", "  1.").replace("  3. Stay", "❯ 3. Stay")
    herdr.screen = selected if closing == "enter" else dialog
    herdr.reads = [dialog, herdr.screen]
    send = herdr.agent_send_keys
    attempts = []

    def send_key(target, *keys, by_pane=False):
        attempts.append((target, *keys, by_pane))
        if keys == (closing,) and sum(item[1] == closing for item in attempts) <= 2:
            raise error
        return send(target, *keys, by_pane=by_pane)

    herdr.agent_send_keys = Mock(side_effect=send_key)
    session = team.session("a")
    rt.confirm_exit(session, team.state)
    assert attempts == [("p-a", "3", True), ("p-a", closing, True)]
    rt.clock.sleep(29)
    rt.confirm_exit(session, team.state)
    assert len(attempts) == 2
    rt.clock.sleep(1)
    rt.confirm_exit(session, team.state)
    assert attempts == [("p-a", "3", True), ("p-a", closing, True), ("p-a", closing, True)]
    rt.clock.sleep(59)
    rt.confirm_exit(session, team.state)
    assert len(attempts) == 3
    rt.clock.sleep(1)
    rt.confirm_exit(session, team.state)
    assert attempts == [("p-a", "3", True)] + [("p-a", closing, True)] * 3
    assert herdr.keys == [("p-a", "3"), ("p-a", closing)]
    assert herdr.key_groups == ["pane", "pane"]
    assert len(rt.files.read_text(fault_log_path(rt.ports.child_env()["HOME"])).splitlines()) == 1
