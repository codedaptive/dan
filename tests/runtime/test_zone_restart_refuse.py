# codechi:test zit
"""The agent-effort guard's restart refusal, run in process at the hook's interface (SPEC v5.5 §9 step 9)."""
from dan.hooks.session import Session
from dan.testing.hooks import tree_inputs
import io
import os
import json
import sys

import pytest

from dan.hooks.agent_effort_guard.main import main


def setup_seat(tmp_path, monkeypatch, case):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_SESSION", "seat-key")
    manifest = tmp_path / "team.toml"
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    root = tmp_path / "devlop/x-team" if case.get("default_root") else tmp_path / "root"
    manifest.write_text(
        "not = [toml" if case.get("bad_manifest") else
        'product = "x"\n' if case.get("default_root") else
        'product = "x"\nworktree_root = ' + json.dumps(str(root)) + "\n"
    )
    state = root / "team/v2/state.json"
    state.parent.mkdir(parents=True)
    state.write_text("not json" if case.get("bad_state") else json.dumps({
        "seat-key": case.get("record", {"restart_pending": True}),
    }))
    data = {
        "session_id": "session-123",
        "tool_name": case.get("tool", "Agent"),
        "tool_input": {"subagent_type": "port-coder-1", "description": "Task", "prompt": "Do it"},
    }
    if case.get("agent_id"):
        data["agent_id"] = case["agent_id"]
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data)))


@pytest.mark.parametrize("case", [
    pytest.param({"record": {
        "restart_pending": True,
        "restart_at": "2026-12-01T10:00:00",
        "restart_files": ["agents/zone-coordinator.md", ".claude/settings.json"],
    }}, id="marked-agent-details"),
    pytest.param({}, id="marked-agent"),
    pytest.param({"tool": "Task"}, id="marked-task"),
    pytest.param({"default_root": True}, id="default-root"),
    pytest.param({"record": {"other": True}}, id="unmarked"),
    pytest.param({"tool": "Bash"}, id="marked-bash"),
    pytest.param({"agent_id": "a1b2c3"}, id="subagent-call"),
    pytest.param({"bad_state": True}, id="state-not-json"),
    pytest.param({"bad_manifest": True}, id="manifest-not-toml"),
])
def test_restart_mark_allows_start(tmp_path, monkeypatch, capsys, case):
    setup_seat(tmp_path, monkeypatch, case)
    ctx = Session(**tree_inputs(tmp_path, dict(os.environ), sys.stdin.read()))
    ctx.stdout = sys.stdout
    assert main(ctx.stdin, lambda: ctx) == 0
    assert capsys.readouterr().out == ""
