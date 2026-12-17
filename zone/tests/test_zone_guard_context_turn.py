# codechi:test zit
"""Herdr's PostToolUse warning is recorded once for the main seat."""
import json

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.mode_context import mode_context
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("lane", [True, False])
def test_turn_end_warning(lane):
    env = {"CODETEAM_RUNTIME": "herdr", "CODETEAM_SESSION": "a", "CODETEAM_HOME": "/tool",
           "CODETEAM_MANIFEST": "/teams/sample.toml", "CODETEAM_CTX_WINDOW": "520000"}
    if lane:
        env["CODETEAM_SWT"] = "/crew/repo"
    ctx = Session(**hook_inputs(env))
    ctx.ports.clock.sleep(10)
    files = ctx.ports.files
    usage = {"input_tokens": 363_900, "output_tokens": 100}
    files.write("/a.jsonl", json.dumps({"type": "assistant", "message": {"usage": usage}}))
    event = {"session_id": "sid", "transcript_path": "/a.jsonl"}
    mode_context(ctx, dict(event, agent_id="lead"))
    assert ctx.stdout.getvalue() == ""
    mode_context(ctx, event)
    mode_context(ctx, event)
    text = json.loads(ctx.stdout.getvalue())["hookSpecificOutput"]["additionalContext"]
    assert "start no new one" in text and "/compact at that turn end" in text and "idle" not in text
    assert "resume line" in text and "Mail waits" in text
    path = "/crew/ledger/ctx-state.json" if lane else "/tool/run/ctx/sample-a.json"
    assert json.loads(files.read_text(path)) == {"session": "sid", "prompted": 10, "at": 364_000}
