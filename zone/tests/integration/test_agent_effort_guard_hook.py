# codechi:test zut
"""Run agent-effort-guard with fake ports and inspect its output and log."""
import json
from pathlib import Path

import pytest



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


def run_hook(tmp_path, payload, *, hook=HOOK, codeteam_home=True, raw=False):
    from types import SimpleNamespace
    from dan.hooks.agent_effort_guard.main import main
    from dan.hooks.session import Session
    from dan.testing.hooks import hook_inputs

    env = {"HOME": str(tmp_path / "home")}
    if codeteam_home:
        env["CODETEAM_HOME"] = str(tmp_path / "ct")
    ctx = Session(**hook_inputs(env, payload if raw else json.dumps(payload), root=hook.parents[2]))
    status = main(ctx.stdin, lambda: ctx)
    return SimpleNamespace(returncode=status, stdout=ctx.stdout.getvalue(),
                           stderr=ctx.stderr.getvalue(), files=ctx.ports.files)


def read_rows(result, path):
    if not result.files.exists(path):
        return []
    return [json.loads(line) for line in result.files.read_text(path).splitlines()]


def assert_kept_row(result, path, model, effort, effort_action):
    rows = read_rows(result, path)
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


def dropped_row(result, tmp_path):
    assert not result.files.exists(legacy_log(tmp_path))
    return read_rows(result, tmp_path / "ct" / LOG_SUFFIX)


@pytest.mark.parametrize("tool,model", [
    ("spawn_agent", "sonnet"),
    ("collaborationspawn_agent", "opus"),
])
def test_codex_spawn_refuses_claude_aliases(tmp_path, tool, model):
    result = run_hook(tmp_path, {"tool_name": tool, "tool_input": {"agent_type": "worker", "model": model}})
    assert result.returncode == 2
    assert model in result.stderr
    assert "codex" in result.stderr.lower()
    assert result.stdout == ""


@pytest.mark.parametrize("tool, fields, updated, logged_model, logged_effort, action", [
    ("Agent", {"model": "claude-opus-5-5", "effort": "medium"}, None, "claude-opus-5-5", "medium", "kept"),
    ("Agent", {"model": "claude-opus-5-5", "effort": "high"}, None, "claude-opus-5-5", "high", "kept"),
    ("Agent", {"model": "claude-opus-5-5", "effort": "xhigh"}, None, "claude-opus-5-5", "xhigh", "kept"),
    ("Agent", {"model": "claude-opus-5-5", "effort": "low"}, {"model": "claude-opus-5-5"}, "claude-opus-5-5", "low", "dropped"),
    ("Agent", {"model": "claude-opus-5-5", "effort": "max"}, {"model": "claude-opus-5-5"}, "claude-opus-5-5", "max", "dropped"),
    ("Agent", {"model": "claude-opus-5-5", "effort": "High"}, {"model": "claude-opus-5-5"}, "claude-opus-5-5", "High", "dropped"),
    ("Agent", {"model": "claude-opus-5-5", "effort": "minimal"}, {"model": "claude-opus-5-5"}, "claude-opus-5-5", "minimal", "dropped"),
    ("Agent", {"effort": "low"}, {}, "no model given", "low", "dropped"),
    ("Agent", {"model": "claude-opus-5-5", "effort": ""}, None, "claude-opus-5-5", "no effort given", "none"),
    ("Agent", {"model": "claude-opus-5-5"}, None, "claude-opus-5-5", "no effort given", "none"),
    ("Agent", {}, None, "no model given", "no effort given", "none"),
    ("Agent", {"effort": "high"}, None, "no model given", "high", "kept"),
    ("Agent", {"model": ""}, None, "no model given", "no effort given", "none"),
    ("Task", {"model": "claude-opus-5-5", "effort": "high"}, None, "claude-opus-5-5", "high", "kept"),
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
        started = "model 'claude-opus-5-5'" if logged_model == "claude-opus-5-5" else "no model given"
        assert f"bakeoff-worker started with {started};" in reason
        assert f"the effort '{logged_effort}' was dropped" in reason
        assert "may set only medium, high or xhigh" in reason
    assert_kept_row(result, tmp_path / "ct" / LOG_SUFFIX, logged_model, logged_effort, action)


@pytest.mark.parametrize("agent, effort", [
    ("port-coder-1", "medium"), ("port-coder-1", "high"), ("port-coder-1", "xhigh"),
    ("bakeoff-worker-2", "high"), ("Bakeoff-Worker", "high"),
])
def test_other_agent_drops_model_and_effort(tmp_path, agent, effort):
    result = run_hook(tmp_path, payload(agent, model="fable", effort=effort))
    assert_updated(result, {
        "subagent_type": agent, "description": "A task description", "prompt": "Do the task",
    })
    rows = dropped_row(result, tmp_path)
    assert len(rows) == 1
    assert rows[0]["agent"] == agent
    assert rows[0]["set"] == {"model": "fable", "effort": effort}
    assert rows[0]["action"] == "dropped"


def test_other_agent_without_fields_is_silent(tmp_path):
    result = run_hook(tmp_path, payload("port-coder-1"))
    assert result.returncode == 0
    assert result.stdout == ""
    assert not read_rows(result, tmp_path / "ct" / LOG_SUFFIX)
    assert not read_rows(result, legacy_log(tmp_path))


def test_log_uses_codeteam_home_and_creates_folders(tmp_path):
    result = run_hook(tmp_path, payload("bakeoff-worker", model="claude-opus-5-5"))
    assert result.returncode == 0
    assert_kept_row(result, tmp_path / "ct" / LOG_SUFFIX, "claude-opus-5-5", "no effort given", "none")
    assert not any("agent-effort-guard.log" in names for _, _, names in result.files.walk(tmp_path / "home"))


def test_unset_codeteam_home_logs_in_hook_repo(tmp_path):
    copied_hooks = tmp_path / "repo" / "share" / "claude-hooks"
    result = run_hook(
        tmp_path, payload("bakeoff-worker", model="claude-opus-5-5"),
        hook=copied_hooks / HOOK.name, codeteam_home=False,
    )
    assert result.returncode == 0
    assert_kept_row(result, tmp_path / "repo" / LOG_SUFFIX, "claude-opus-5-5", "no effort given", "none")
    assert not any("agent-effort-guard.log" in names for _, _, names in result.files.walk(tmp_path / "home"))


def test_non_agent_tool_is_silent(tmp_path):
    data = payload("bakeoff-worker", model="fable")
    data["tool_name"] = "Bash"
    result = run_hook(tmp_path, data)
    assert result.returncode == 0
    assert result.stdout == ""
    assert not read_rows(result, tmp_path / "ct" / LOG_SUFFIX)
    assert not read_rows(result, legacy_log(tmp_path))


def test_bad_json_is_silent(tmp_path):
    result = run_hook(tmp_path, "{not json", raw=True)
    assert result.returncode == 0
    assert result.stdout == ""
    assert not read_rows(result, tmp_path / "ct" / LOG_SUFFIX)
    assert not read_rows(result, legacy_log(tmp_path))
