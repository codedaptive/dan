import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


REPO = Path(__file__).resolve().parents[2]
HOOK = REPO / "share" / "claude-hooks" / "agent-effort-guard.py"


def payload(agent, **fields):
    return {
        "session_id": "session-123",
        "tool_name": "Agent",
        "tool_input": {
            "subagent_type": agent,
            "description": "A task description",
            "prompt": "Do the task",
            **fields,
        },
    }


def assert_updated(result, expected):
    assert result.returncode == 0
    output = json.loads(result.stdout)
    assert set(output) == {"hookSpecificOutput"}
    hook_output = output["hookSpecificOutput"]
    assert set(hook_output) == {
        "hookEventName", "permissionDecision", "permissionDecisionReason", "updatedInput"
    }
    assert hook_output["hookEventName"] == "PreToolUse"
    assert hook_output["permissionDecision"] == "allow"
    assert isinstance(hook_output["permissionDecisionReason"], str)
    assert hook_output["updatedInput"] == expected


@pytest.fixture
def effort_guard(monkeypatch):
    monkeypatch.syspath_prepend(str(HOOK.parent))
    spec = importlib.util.spec_from_file_location("agent_effort_guard", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_bakeoff_dropped_effort_without_model_reason(effort_guard, monkeypatch, capsys):
    rows = []
    monkeypatch.setattr(effort_guard, "append_row", rows.append)
    data = payload("bakeoff-worker", effort="low")
    effort_guard.start_bakeoff(data["tool_input"], data["session_id"], "fixed-time")
    result = SimpleNamespace(returncode=0, stdout=capsys.readouterr().out)
    assert_updated(result, {
        "subagent_type": "bakeoff-worker", "description": "A task description",
        "prompt": "Do the task",
    })
    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecisionReason"] == (
        "bakeoff-worker started with no model given; the effort 'low' was dropped, "
        "as a bake-off may set only medium, high or xhigh"
    )
    assert rows == [{
        "t": "fixed-time", "session": "session-123", "agent": "bakeoff-worker",
        "description": "A task description", "model": "no model given", "action": "kept",
        "effort": "low", "effort_action": "dropped",
    }]


def test_bakeoff_dropped_effort_with_model_reason(effort_guard, monkeypatch, capsys):
    rows = []
    monkeypatch.setattr(effort_guard, "append_row", rows.append)
    data = payload("bakeoff-worker", model="fable", effort="low")
    effort_guard.start_bakeoff(data["tool_input"], data["session_id"], "fixed-time")
    result = SimpleNamespace(returncode=0, stdout=capsys.readouterr().out)
    assert_updated(result, {
        "subagent_type": "bakeoff-worker", "description": "A task description",
        "prompt": "Do the task", "model": "fable",
    })
    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecisionReason"] == (
        "bakeoff-worker started with model 'fable'; the effort 'low' was dropped, "
        "as a bake-off may set only medium, high or xhigh"
    )
    assert rows == [{
        "t": "fixed-time", "session": "session-123", "agent": "bakeoff-worker",
        "description": "A task description", "model": "fable", "action": "kept",
        "effort": "low", "effort_action": "dropped",
    }]
