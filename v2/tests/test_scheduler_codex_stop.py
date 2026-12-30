from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.model.errors import HerdrError
from dan.paths.fault_log import fault_log_path
from dan.testing.scheduler_codex import seat_harness_stand_in
from loop_support import SCREEN_EMPTY, SCREEN_TYPED


@pytest.mark.parametrize("harness,reason,old,new,expected", [
    pytest.param("codex", "idle", "", "", True, id="codex-idle"),
    pytest.param("codex", "asked", "", "", True, id="codex-asked"),
    pytest.param("codex", "idle", "› Ask Codex to do anything", "", False, id="no-composer"),
    pytest.param("codex", "idle", "? for shortcuts", "Command Center · enter open", False, id="command-center"),
    pytest.param("codex", "asked", "› Ask Codex to do anything", "› A draft", False, id="asked-draft"),
    pytest.param("agy", "idle", "", "", True, id="agy-idle"),
    pytest.param("grok", "asked", "", "", True, id="grok-asked"),
    pytest.param("claude_code", "idle", "", "", True, id="claude-idle"),
    pytest.param("claude_code", "asked", "", "", True, id="claude-asked"),
])
def test_stop_transport(scenario, harness, reason, old, new, expected):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": harness})
    team.state["a"]["status"] = "idle"
    screen = (Path(__file__).parent / "fixtures/codex/panes/idle-startup.txt").read_text()
    herdr.screen = screen.replace(old, new) if harness == "codex" and old else (
        screen if harness == "codex" else SCREEN_EMPTY
    )

    assert rt.stop(team.session("a"), team.state, reason) is expected
    assert herdr.prompts == ([("a", "/exit")] if expected and harness == "claude_code" else [])
    assert herdr.typed == ([("a", "/exit")] if expected and harness != "claude_code" else [])
    assert herdr.keys == ([("p-a", "enter")] if expected and harness != "claude_code" else [])
    assert herdr.key_groups == (["pane"] if expected and harness != "claude_code" else [])
    if expected:
        assert team.state["a"]["stop_reason"] == reason
        assert team.state["a"]["exit_confirmed"] is False


@pytest.mark.parametrize("harness,failure,reason", [
    pytest.param("codex", "agent_type", "idle", id="typing-idle"),
    pytest.param("codex", "agent_send_keys", "sleep", id="enter-sleep"),
    pytest.param("agy", "agent_type", "idle", id="agy-typing-idle"),
    pytest.param("grok", "agent_type", "sleep", id="grok-typing-sleep"),
    pytest.param("claude_code", "agent_prompt", "swap", id="claude-swap"),
    pytest.param("claude_code", "agent_prompt", "agents", id="claude-agents"),
])
def test_stop_refusal_backoff_and_episode(scenario, harness, failure, reason):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": harness})
    team.state["a"]["status"] = "idle"
    screen = ((Path(__file__).parent / "fixtures/codex/panes/idle-startup.txt").read_text()
              if harness == "codex" else SCREEN_EMPTY)
    for name in ("agent_identity", "agent_screen", "agent_type", "agent_send_keys", "agent_prompt"):
        setattr(herdr, name, Mock(wraps=getattr(herdr, name)))
    method = getattr(herdr, failure)
    method.side_effect = HerdrError("agent_not_ready")
    session, rec = team.session("a"), team.state["a"]
    fault_path = fault_log_path(rt.ports.child_env()["HOME"])

    for attempt, delay in enumerate((30, 60, 120, 240, 480, 600, 600), 1):
        herdr.screen = screen
        assert rt.stop(session, team.state, reason) is False
        assert method.call_count == attempt
        faults = rt.files.read_text(fault_path).splitlines()
        assert len(faults) == 1
        fault = parse_fault_line(faults[0])
        assert fault is not None
        assert (fault.reason, fault.folder) == ("stop-refused", str(session.cwd))
        calls = tuple(getattr(herdr, name).call_count for name in
                      ("agent_identity", "agent_screen", "agent_type", "agent_send_keys", "agent_prompt"))
        logs = rt.log.call_count
        assert logs == 1
        rt.clock.sleep(delay - 1)
        assert rt.stop(session, team.state, reason) is False
        assert tuple(getattr(herdr, name).call_count for name in
                     ("agent_identity", "agent_screen", "agent_type", "agent_send_keys", "agent_prompt")) == calls
        assert rt.log.call_count == logs
        rt.clock.sleep(1)

    method.side_effect = None
    herdr.screen = screen
    assert rt.stop(session, team.state, reason) is True
    assert method.call_count == 8
    method.side_effect = HerdrError("agent_not_ready")
    herdr.screen = screen
    assert rt.stop(session, team.state, reason) is False
    assert method.call_count == 9
    faults = rt.files.read_text(fault_path).splitlines()
    assert len(faults) == 2
    fault = parse_fault_line(faults[1])
    assert fault is not None
    assert (fault.reason, fault.folder) == ("stop-refused", str(session.cwd))


@pytest.mark.parametrize("asked_refused", [
    pytest.param(False, id="asked-success-keeps-deadline"),
    pytest.param(True, id="asked-refusal-extends-deadline"),
])
def test_stop_asked_refusal_bypasses_delay(scenario, asked_refused):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    team.state["a"]["status"] = "idle"
    screen = (Path(__file__).parent / "fixtures/codex/panes/idle-startup.txt").read_text()
    herdr.screen = screen
    herdr.agent_type = Mock(wraps=herdr.agent_type, side_effect=HerdrError("agent_not_ready"))
    session = team.session("a")
    assert rt.stop(session, team.state, "idle") is False
    refused_at = rt.clock.now()
    logs = rt.log.call_count
    assert logs == 1
    rt.clock.sleep(1)
    if not asked_refused:
        herdr.agent_type.side_effect = None
    assert rt.stop(session, team.state, "asked") is (not asked_refused)
    assert herdr.agent_type.call_count == 2
    assert rt.log.call_count == logs + (0 if asked_refused else 1)
    herdr.agent_type.side_effect = None
    herdr.screen = screen
    deadline = refused_at + (61 if asked_refused else 30)
    rt.clock.sleep(deadline - 1 - rt.clock.now())
    assert rt.stop(session, team.state, "idle") is False
    assert herdr.agent_type.call_count == 2
    assert rt.log.call_count == logs + (0 if asked_refused else 1)
    rt.clock.sleep(deadline - rt.clock.now())
    assert rt.stop(session, team.state, "idle") is True
    assert herdr.agent_type.call_count == 3
    faults = rt.files.read_text(fault_log_path(rt.ports.child_env()["HOME"])).splitlines()
    assert len(faults) == 1
    fault = parse_fault_line(faults[0])
    assert fault is not None
    assert (fault.reason, fault.folder) == ("stop-refused", str(session.cwd))


def test_stop_legacy_exit_pending_recovers_before_mail(scenario):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    rec = team.state["a"]
    rec["status"] = "idle"
    rec["exit_pending"] = {"pane": "p-a", "start": rec.get("starting_at"), "reason": "idle",
                           "retry_at": rt.clock.now() + 30}
    herdr.screen = (Path(__file__).parent / "fixtures/codex/panes/idle-startup.txt").read_text().replace(
        "› Ask Codex to do anything", "› /exit")
    mid = store.add("team", "sender", "NOTE", "a", "a", "waiting mail")
    session = team.session("a")
    rt.clock.sleep(29)
    rt.deliver(session, (mid,), team.state)
    assert herdr.keys == []
    assert herdr.typed == []
    assert store.get(mid)["state"] == "queued"
    rt.clock.sleep(1)
    rt.deliver(session, (mid,), team.state)
    assert herdr.keys == [("p-a", "enter")]
    assert herdr.key_groups == ["pane"]
    assert herdr.typed == []
    assert herdr.prompts == []
    assert store.get(mid)["state"] == "queued"


@pytest.mark.parametrize("harness,draft,expected,mail,reason", [
    pytest.param("codex", "/exit", True, False, "idle", id="own-exit"),
    pytest.param("codex", "human text", False, False, "idle", id="changed-draft"),
    pytest.param("codex", "/exit", True, True, "idle", id="mail-during-idle-delay"),
    pytest.param("codex", "/exit", True, True, "asked", id="mail-after-asked-refusal"),
    pytest.param("agy", "human text", False, False, "idle", id="agy-changed-draft"),
    pytest.param("grok", "human text", False, False, "idle", id="grok-changed-draft"),
])
def test_stop_retries_refused_enter_with_visible_draft(scenario, harness, draft, expected, mail, reason):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": harness})
    rec = team.state["a"]
    rec["status"] = "idle"
    screen = ((Path(__file__).parent / "fixtures/codex/panes/idle-startup.txt").read_text()
              if harness == "codex" else SCREEN_EMPTY)
    herdr.screen = screen
    original_type = herdr.agent_type

    def type_into_composer(target, text):
        pane = original_type(target, text)
        herdr.screen = (screen.replace("› Ask Codex to do anything", f"› {text}") if harness == "codex"
                        else SCREEN_TYPED.replace("please also check the", text))
        return pane

    herdr.agent_type = Mock(side_effect=type_into_composer)
    herdr.agent_send_keys = Mock(wraps=herdr.agent_send_keys, side_effect=HerdrError("agent_not_ready"))
    session = team.session("a")
    assert rt.stop(session, team.state, reason) is False
    assert "/exit" in herdr.screen
    assert not rec.get("draft_since")
    herdr.agent_send_keys.side_effect = None
    if mail:
        mid = rt.store.add("team", "sender", "NOTE", "a", "a", "waiting mail")
        assert rt.screen_hold(session, team.state, own_paste="mail")
        assert rt.store.get(mid)["state"] == "queued"
        assert herdr.agent_send_keys.call_count == 1
        assert herdr.prompts == []
    rt.clock.sleep(29)
    if mail:
        assert rt.screen_hold(session, team.state, own_paste="mail")
        assert rt.store.get(mid)["state"] == "queued"
    else:
        assert rt.stop(session, team.state, "idle") is False
    assert herdr.agent_send_keys.call_count == 1
    assert not rec.get("draft_since")
    rt.clock.sleep(1)
    if draft != "/exit":
        herdr.screen = (screen.replace("› Ask Codex to do anything", f"› {draft}") if harness == "codex"
                        else SCREEN_TYPED.replace("please also check the", draft))
    if mail:
        assert rt.screen_hold(session, team.state, own_paste="mail")
        assert rt.store.get(mid)["state"] == "queued"
        assert herdr.prompts == []
    else:
        assert rt.stop(session, team.state, reason) is expected
    herdr.agent_type.assert_called_once_with("a", "/exit")
    if expected:
        assert herdr.agent_send_keys.call_count == 2
        herdr.agent_send_keys.assert_called_with("p-a", "enter", by_pane=True)
        assert not rec.get("draft_since")
        assert rec["stopping_at"]
        assert rec["exit_confirmed"] is False
        assert rec["stop_reason"] == reason
    else:
        assert herdr.agent_send_keys.call_count == 1
        assert "human text" in herdr.screen
