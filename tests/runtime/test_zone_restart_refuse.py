"""The agent-effort guard's restart refusal, run in process at the hook's interface (SPEC v5.5 §9 step 9)."""
import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
from agent_effort_guard.main import main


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


@pytest.mark.parametrize("case, expected", [
    pytest.param({"record": {
        "restart_pending": True,
        "restart_at": "2026-12-01T10:00:00",
        "restart_files": ["agents/zone-coordinator.md", ".claude/settings.json"],
    }}, ("restart_pending", "2026-12-01T10:00:00", "agents/zone-coordinator.md",
         ".claude/settings.json"), id="marked-agent-details"),
    pytest.param({}, ("restart_pending",), id="marked-agent"),
    pytest.param({"tool": "Task"}, ("restart_pending",), id="marked-task"),
    pytest.param({"default_root": True}, ("restart_pending",), id="default-root"),
    pytest.param({"record": {"other": True}}, (), id="unmarked"),
    pytest.param({"tool": "Bash"}, (), id="marked-bash"),
    pytest.param({"agent_id": "a1b2c3"}, (), id="subagent-call"),
    pytest.param({"bad_state": True}, (), id="state-not-json"),
    pytest.param({"bad_manifest": True}, (), id="manifest-not-toml"),
])
def test_restart_pending_refuses_seat_start(tmp_path, monkeypatch, capsys, case, expected):
    setup_seat(tmp_path, monkeypatch, case)
    assert main() == 0
    stdout = capsys.readouterr().out
    if not expected:
        assert stdout == ""
        return
    output = json.loads(stdout)
    assert set(output) == {"hookSpecificOutput"}
    hook_output = output["hookSpecificOutput"]
    assert set(hook_output) == {"hookEventName", "permissionDecision", "permissionDecisionReason"}
    assert hook_output["hookEventName"] == "PreToolUse"
    assert hook_output["permissionDecision"] == "deny"
    reason = hook_output["permissionDecisionReason"]
    assert isinstance(reason, str)
    assert "Do not retry" in reason
    for token in expected:
        assert token in reason
