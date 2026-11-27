"""Run agent-effort-guard as a subprocess and inspect its output and log."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

HOOK = Path(__file__).resolve().parents[3] / "share" / "claude-hooks" / "agent-effort-guard.py"


def payload(agent, **fields):
    return {"session_id": "session-123", "tool_name": "Agent", "tool_input": {
        "subagent_type": agent, "description": "A task description", "prompt": "Do the task", **fields,
    }}


def assert_updated(result, expected):
    assert result.returncode == 0
    output = json.loads(result.stdout)
    assert set(output) == {"hookSpecificOutput"}
    hook_output = output["hookSpecificOutput"]
    assert set(hook_output) == {"hookEventName", "permissionDecision", "permissionDecisionReason", "updatedInput"}
    assert hook_output["hookEventName"] == "PreToolUse"
    assert hook_output["permissionDecision"] == "allow"
    assert isinstance(hook_output["permissionDecisionReason"], str)
    assert hook_output["updatedInput"] == expected


LOG_SUFFIX = Path("scratchpad/usage/agent-effort-guard.log")
# 300 s: the hook reads one JSON payload and appends at most one log line, well under a second, so the bound leaves
# a busy machine hundreds of times that; it is there to end a hook that never returns.
HOOK_BOUND = 300


def run_hook(tmp_path, payload, *, hook=HOOK, codeteam_home=True, raw=False):
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    if codeteam_home:
        env["CODETEAM_HOME"] = str(tmp_path / "ct")
    else:
        env.pop("CODETEAM_HOME", None)
    args = [sys.executable, str(hook)]
    try:
        return subprocess.run(
            args,
            input=payload if raw else json.dumps(payload),
            capture_output=True,
            text=True,
            env=env,
            timeout=HOOK_BOUND,
        )
    except subprocess.TimeoutExpired:
        pytest.fail(f"{args!r} did not return within {HOOK_BOUND} s")


def read_rows(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def assert_kept_row(path, model, effort, effort_action):
    rows = read_rows(path)
    assert len(rows) == 1
    row = rows[0]
    assert isinstance(row.pop("t"), str)
    assert row == {
        "session": "session-123",
        "agent": "bakeoff-worker",
        "description": "A task description",
        "model": model,
        "action": "kept",
        "effort": effort,
        "effort_action": effort_action,
    }


def legacy_log(tmp_path):
    return tmp_path / "home" / "devlop" / "codeteam" / LOG_SUFFIX


def dropped_row(tmp_path):
    assert not legacy_log(tmp_path).exists()
    return read_rows(tmp_path / "ct" / LOG_SUFFIX)


@pytest.mark.parametrize("tool, fields, updated, logged_model, logged_effort, action", [
    ("Agent", {"model": "fable", "effort": "medium"}, None, "fable", "medium", "kept"),
    ("Agent", {"model": "fable", "effort": "high"}, None, "fable", "high", "kept"),
    ("Agent", {"model": "fable", "effort": "xhigh"}, None, "fable", "xhigh", "kept"),
    ("Agent", {"model": "fable", "effort": "low"}, {"model": "fable"}, "fable", "low", "dropped"),
    ("Agent", {"model": "fable", "effort": "max"}, {"model": "fable"}, "fable", "max", "dropped"),
    ("Agent", {"model": "fable", "effort": "High"}, {"model": "fable"}, "fable", "High", "dropped"),
    ("Agent", {"model": "fable", "effort": "minimal"}, {"model": "fable"}, "fable", "minimal", "dropped"),
    ("Agent", {"effort": "low"}, {}, "no model given", "low", "dropped"),
    ("Agent", {"model": "fable", "effort": ""}, None, "fable", "no effort given", "none"),
    ("Agent", {"model": "fable"}, None, "fable", "no effort given", "none"),
    ("Agent", {}, None, "no model given", "no effort given", "none"),
    ("Agent", {"effort": "high"}, None, "no model given", "high", "kept"),
    ("Agent", {"model": ""}, None, "no model given", "no effort given", "none"),
    ("Task", {"model": "fable", "effort": "high"}, None, "fable", "high", "kept"),
])
def test_bakeoff_start(tmp_path, tool, fields, updated, logged_model, logged_effort, action):
    data = payload("bakeoff-worker", **fields)
    data["tool_name"] = tool
    result = run_hook(tmp_path, data)
    if updated is None:
        assert (result.returncode, result.stdout) == (0, "")
    else:
        assert_updated(result, {
            "subagent_type": "bakeoff-worker", "description": "A task description",
            "prompt": "Do the task", **updated,
        })
        reason = json.loads(result.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        started = "model 'fable'" if logged_model == "fable" else "no model given"
        assert f"bakeoff-worker started with {started};" in reason
        assert f"the effort '{logged_effort}' was dropped" in reason
        assert "may set only medium, high or xhigh" in reason
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, logged_model, logged_effort, action)


@pytest.mark.parametrize("agent, effort", [
    ("port-coder-1", "medium"), ("port-coder-1", "high"), ("port-coder-1", "xhigh"),
    ("x:bakeoff-worker", "high"), ("bakeoff-worker-2", "high"), ("Bakeoff-Worker", "high"),
])
def test_other_agent_drops_model_and_effort(tmp_path, agent, effort):
    result = run_hook(tmp_path, payload(agent, model="fable", effort=effort))
    assert_updated(result, {
        "subagent_type": agent, "description": "A task description", "prompt": "Do the task",
    })
    rows = dropped_row(tmp_path)
    assert len(rows) == 1
    assert rows[0]["agent"] == agent
    assert rows[0]["set"] == {"model": "fable", "effort": effort}
    assert rows[0]["action"] == "dropped"


def test_other_agent_without_fields_is_silent(tmp_path):
    result = run_hook(tmp_path, payload("port-coder-1"))
    assert result.returncode == 0
    assert result.stdout == ""
    assert not read_rows(tmp_path / "ct" / LOG_SUFFIX)
    assert not read_rows(legacy_log(tmp_path))


def test_log_uses_codeteam_home_and_creates_folders(tmp_path):
    result = run_hook(tmp_path, payload("bakeoff-worker", model="fable"))
    assert result.returncode == 0
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, "fable", "no effort given", "none")
    assert not list((tmp_path / "home").rglob("agent-effort-guard.log"))


def test_unset_codeteam_home_logs_in_hook_repo(tmp_path):
    copied_hooks = tmp_path / "repo" / "share" / "claude-hooks"
    shutil.copytree(HOOK.parent, copied_hooks)
    result = run_hook(
        tmp_path, payload("bakeoff-worker", model="fable"),
        hook=copied_hooks / HOOK.name, codeteam_home=False,
    )
    assert result.returncode == 0
    assert_kept_row(tmp_path / "repo" / LOG_SUFFIX, "fable", "no effort given", "none")
    assert not list((tmp_path / "home").rglob("agent-effort-guard.log"))


def test_non_agent_tool_is_silent(tmp_path):
    data = payload("bakeoff-worker", model="fable")
    data["tool_name"] = "Bash"
    result = run_hook(tmp_path, data)
    assert result.returncode == 0
    assert result.stdout == ""
    assert not read_rows(tmp_path / "ct" / LOG_SUFFIX)
    assert not read_rows(legacy_log(tmp_path))


def test_bad_json_is_silent(tmp_path):
    result = run_hook(tmp_path, "{not json", raw=True)
    assert result.returncode == 0
    assert result.stdout == ""
    assert not read_rows(tmp_path / "ct" / LOG_SUFFIX)
    assert not read_rows(legacy_log(tmp_path))
