# codechi:test zit
"""Exact status line and effort-mode transitions, with private state and a fixed clock."""
from dan.paths.env_name import env_name
import json

import pytest

from dan.hooks.effort_mode.main import main
from dan.hooks.metrics import capture
from dan.hooks.session import Session
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("now_ns,ts", [
    (0, "1970-01-01T00:00:00+00:00"),
    (123456789, "1970-01-01T00:00:00.123456+00:00"),
])
def test_status_totals(now_ns, ts):
    event = dict(session_id="s", model={"display_name": "Opus"}, workspace={"current_dir": "/x/project"},
                 context_window={"total_input_tokens": 1900, "total_output_tokens": 1100},
                 cost={"total_cost_usd": 2.25})
    ctx = Session(**hook_inputs(raw=json.dumps(event)))
    files = ctx.ports.files
    ctx.ports.clock.wall_ns = now_ns
    assert capture(ctx.stdin, files, ctx.ports.clock, "/metrics", "/") == "[Opus] 3k tok  $2.25"
    assert json.loads(files.read_text("/metrics/project.jsonl")) == dict(
        ts=ts, session_id="s", cwd="/x/project", model="Opus",
        total_input_tokens=1900, total_output_tokens=1100, total_cost_usd=2.25, raw=event)


def test_mode_changes_once():
    env = dict(**{env_name('CODETEAM_EFFORT_STATE'): "~/state"}, **{env_name('CODETEAM_EFFORT'): "high"}, **{env_name('CODETEAM_EFFORT_LADDERS'): "/modes"})
    files = hook_inputs()["ports"].files
    files.write("/modes", json.dumps({"_aliases": {"sonnet": "opus"}, "lead": {"opus": {
        "high": {"mode": "build", "text": "Build."}, "medium": {"mode": "read", "text": "Read."}}}}))
    files.write("/transcript", '{"type":"assistant","message":{"model":"claude-sonnet"}}\n')

    def event(name, **data):
        raw = json.dumps(dict(hook_event_name=name, session_id="turn", agent_type="lead", **data))
        ctx = Session(**hook_inputs(env, raw, files=files))
        assert main(ctx.stdin, lambda: ctx) == 0
        return json.loads(ctx.stdout.getvalue() or "null")

    assert event("SessionStart", model="opus") == {"hookSpecificOutput": {
        "hookEventName": "SessionStart", "additionalContext": "Effort is now high (build). This replaces any "
        "earlier mode instructions.\nBuild.\nEnd every turn with the tag [Mode: build]."}}
    assert event("UserPromptSubmit") == {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
        "additionalContext": "Current mode: build (effort high). End your turn with [Mode: build]."}}
    change = dict(effort={"level": "medium"}, transcript_path="/transcript")
    assert event("Stop", **change) == {"decision": "block", "reason": "Effort is now medium (read). This replaces "
        "any earlier mode instructions.\nRead.\nEnd every turn with the tag [Mode: read].\nAcknowledge the new "
        "mode in one line, then end your turn."}
    assert event("Stop", **change) is None
    assert json.loads(files.read_text("/home/state/turn.json")) == dict(level="medium", family="sonnet", mode="read")
    assert event("Stop", effort={"level": "high"}, stop_hook_active=True) is None
    assert event("Stop", effort={"level": "low"}) is None
    assert event("UserPromptSubmit") is None


@pytest.mark.parametrize("event", [
    {"hook_event_name": "PreToolUse", "agent_type": "lead"},
    {"hook_event_name": "Stop"},
    {"hook_event_name": "SessionStart", "agent_type": ""},
    {"hook_event_name": "UserPromptSubmit", "agent_type": None},
])
def test_irrelevant_mode_events_skip_session(event):
    from io import StringIO

    assert main(StringIO(json.dumps(event)), lambda: pytest.fail("unexpected session creation")) == 0
