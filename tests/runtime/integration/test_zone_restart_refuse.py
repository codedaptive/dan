# codechi:test zit
"""A restart_pending mark never blocks an Agent or Task start at the agent-effort guard's hook interface (SPEC v5.5 §9 step 9)."""
from dan.paths.env_name import env_name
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
    monkeypatch.setenv(env_name('CODETEAM_HOME'), str(tmp_path))
    monkeypatch.setenv(env_name('CODETEAM_SESSION'), "seat-key")
    manifest = tmp_path / "team.toml"
    monkeypatch.setenv(env_name('CODETEAM_MANIFEST'), str(manifest))
    root = tmp_path / "root"
    manifest.write_text('product = "x"\nworktree_root = ' + json.dumps(str(root)) + "\n")
    state = root / "team/v2/state.json"
    state.parent.mkdir(parents=True)
    state.write_text(json.dumps({"seat-key": {"restart_pending": True}}))
    data = {
        "session_id": "session-123",
        "tool_name": case["tool"],
        "tool_input": {"subagent_type": "port-coder-1", "description": "Task", "prompt": "Do it"},
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data)))


@pytest.mark.parametrize("case", [
    pytest.param({"tool": "Agent"}, id="marked-agent"),
    pytest.param({"tool": "Task"}, id="marked-task"),
    pytest.param({"tool": "Bash"}, id="marked-bash"),
])
def test_restart_mark_allows_start(tmp_path, monkeypatch, capsys, case):
    setup_seat(tmp_path, monkeypatch, case)
    ctx = Session(**tree_inputs(tmp_path, dict(os.environ), sys.stdin.read()))
    ctx.stdout = sys.stdout
    assert main(ctx.stdin, lambda: ctx) == 0
    assert capsys.readouterr().out == ""
