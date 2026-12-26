# codechi:test zit
"""Run agent-effort-guard with fake ports and inspect its output and log."""
from dan.paths.env_name import env_name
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
    assert result.stdout.strip()
    output = json.loads(result.stdout)
    assert set(output) == {"hookSpecificOutput"}
    hook_output = output["hookSpecificOutput"]
    assert set(hook_output) == {"hookEventName", "permissionDecision", "permissionDecisionReason", "updatedInput"}
    assert isinstance(hook_output["permissionDecisionReason"], str)
    assert hook_output["hookEventName"] == "PreToolUse"
    assert hook_output["permissionDecision"] == "allow"
    assert hook_output["updatedInput"] == expected


LOG_SUFFIX = Path("scratchpad/usage/agent-effort-guard.log")


def run_hook(tmp_path, payload, *, hook=HOOK, codeteam_home=True, raw=False, env=None,
             dirty_folders=None, prepare=None):
    from types import SimpleNamespace
    from dan.hooks.agent_effort_guard.main import main
    from dan.hooks.session import Session
    from dan.testing.hooks import hook_inputs

    hook_env = {"HOME": str(tmp_path / "home")}
    if codeteam_home:
        hook_env[env_name('CODETEAM_HOME')] = str(tmp_path / "ct")
    hook_env.update(env or {})
    ctx = Session(**hook_inputs(hook_env, payload if raw else json.dumps(payload), root=hook.parents[2]))
    if prepare is not None:
        prepare(ctx)
    if dirty_folders is None:
        status = main(ctx.stdin, lambda: ctx)
    else:
        status = main(ctx.stdin, lambda: ctx, dirty_folders=dirty_folders)
    return SimpleNamespace(returncode=status, stdout=ctx.stdout.getvalue(), stderr=ctx.stderr.getvalue(),
                           files=ctx.ports.files, proc=ctx.ports.proc)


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


@pytest.mark.parametrize("tool, agent, model, env, rule_text, fault_reason, log_blocked", [
    pytest.param("Agent", "port-coder-1", "fable", {}, None, None, False, id="claude-fable-allowed"),
    pytest.param("spawn_agent", "port-coder-1", "gpt-5.5", {}, None, None, False, id="codex-gpt-allowed"),
    pytest.param("Agent", "port-coder-1", "neon-1", {}, "neon-1 cannot run on claude_code",
                 "route: agent port-coder-1, model neon-1, harness claude_code", False, id="claude-neon-route"),
    pytest.param("spawn_agent", "port-coder-1", "fable", {}, "Default narrow excludes codex for fable",
                 "manifest-narrow: agent port-coder-1, model fable, harness codex", False, id="codex-fable-narrow"),
    pytest.param("Agent", "port-coder-1", None, {"CLAUDE_CODE_SUBAGENT_MODEL": "neon-1"},
                 "neon-1 cannot run on claude_code", "route: agent port-coder-1, model neon-1, harness claude_code",
                 False, id="claude-env-neon-route"),
    pytest.param("Agent", "bakeoff-worker", "neon-1", {}, "neon-1 cannot run on claude_code",
                 "route: agent bakeoff-worker, model neon-1, harness claude_code", False, id="bakeoff-neon-route"),
    pytest.param("Agent", "port-coder-1", "neon-1", {"CLAUDE_CODE_SUBAGENT_MODEL": "fable"},
                 None, None, False, id="claude-neon-env-fable-allowed"),
    pytest.param("Agent", "port-coder-1", "fable", {"CLAUDE_CODE_SUBAGENT_MODEL": "neon-1"},
                 "neon-1 cannot run on claude_code", "route: agent port-coder-1, model neon-1, harness claude_code",
                 False, id="claude-fable-env-neon-route"),
    pytest.param("collaborationspawn_agent", "port-coder-1", "fable", {}, "Default narrow excludes codex for fable",
                 "manifest-narrow: agent port-coder-1, model fable, harness codex", False, id="collab-fable-narrow"),
    pytest.param("Agent", "port-coder-1", "neon-1", {}, "neon-1 cannot run on claude_code",
                 "route: agent port-coder-1, model neon-1, harness claude_code", True,
                 id="claude-neon-route-log-unwritable"),
])
def test_harness_rules(tmp_path, tool, agent, model, env, rule_text, fault_reason, log_blocked):
    from dan.failures.parse_fault_line import parse_fault_line
    from dan.paths.fault_log import fault_log_path

    base = ({"subagent_type": agent, "description": "A task description", "prompt": "Do the task"}
            if tool == "Agent" else
            {"agent_type": agent, "task_name": "A task description", "message": "Do the task"})
    fields = {"effort" if tool == "Agent" else "reasoning_effort": "high"}
    if model is not None:
        fields["model"] = model
    data = {"session_id": "session-123", "tool_name": tool, "tool_input": {**base, **fields}}
    fault_path = fault_log_path(tmp_path / "home")

    def prepare(ctx):
        if log_blocked:
            ctx.ports.files.ensure_folder(fault_path.parent.parent)
            ctx.ports.files.write_text(fault_path.parent, "blocked")

    result = run_hook(tmp_path, data, env=env, prepare=prepare)
    if rule_text is None:
        assert_updated(result, base)
        assert not result.files.exists(fault_path)
        return
    assert result.returncode == 2
    assert rule_text in result.stderr
    assert result.stdout == ""
    assert not read_rows(result, tmp_path / "ct" / LOG_SUFFIX)
    assert not read_rows(result, legacy_log(tmp_path))
    if log_blocked:
        assert not result.files.exists(fault_path)
        stderr_lines = result.stderr.splitlines()
        assert len(stderr_lines) == 2
        assert any(rule_text in line for line in stderr_lines)
        assert any("fault line" in line and "not written" in line and rule_text not in line for line in stderr_lines)
        return
    lines = result.files.read_text(fault_path).splitlines()
    assert len(lines) == 1
    fault = parse_fault_line(lines[0])
    assert fault is not None
    assert fault.tool == "hooks"
    assert fault.reason == fault_reason
    assert not result.files.exists(tmp_path / "home" / ".claude/audit/hook-events.log")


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
    ("collaborationspawn_agent", {"model": "gpt-5.5", "effort": "medium"}, None, "gpt-5.5", "medium", "kept"),
    ("collaborationspawn_agent", {"model": "gpt-5.5", "effort": "high"}, None, "gpt-5.5", "high", "kept"),
    ("spawn_agent", {"model": "gpt-5.5", "effort": "xhigh"}, None, "gpt-5.5", "xhigh", "kept"),
    ("collaborationspawn_agent", {"model": "gpt-5.5", "effort": "low"}, {"model": "gpt-5.5"}, "gpt-5.5", "low", "dropped"),
    ("spawn_agent", {"effort": "max"}, {}, "no model given", "max", "dropped"),
    ("spawn_agent", {}, None, "no model given", "no effort given", "none"),
])
def test_bakeoff_start(tmp_path, tool, fields, updated, logged_model, logged_effort, action):
    codex = tool in ("collaborationspawn_agent", "spawn_agent")
    base = ({"agent_type": "bakeoff-worker", "task_name": "A task description", "message": "Do the task",
             "fork_turns": True} if codex else
            {"subagent_type": "bakeoff-worker", "description": "A task description", "prompt": "Do the task"})
    if codex and "effort" in fields:
        fields = {("reasoning_effort" if key == "effort" else key): value for key, value in fields.items()}
    data = {"session_id": "session-123", "hook_event_name": "PreToolUse", "tool_name": tool,
            "tool_input": {**base, **fields}}
    result = run_hook(tmp_path, data)
    if updated is None:
        assert (result.returncode, result.stdout) == (0, "")
    else:
        assert_updated(result, {**base, **updated})
        reason = json.loads(result.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        started = f"model '{logged_model}'" if logged_model != "no model given" else "no model given"
        assert f"bakeoff-worker started with {started};" in reason
        assert f"the effort '{logged_effort}' was dropped" in reason
        assert "may set only medium, high or xhigh" in reason
    assert_kept_row(result, tmp_path / "ct" / LOG_SUFFIX, logged_model, logged_effort, action)


@pytest.mark.parametrize("tool, agent, fields, logged", [
    ("Agent", "port-coder-1", {"model": "fable", "effort": "medium"}, {"model": "fable", "effort": "medium"}),
    ("Agent", "port-coder-1", {"model": "fable", "effort": "high"}, {"model": "fable", "effort": "high"}),
    ("Agent", "port-coder-1", {"model": "fable", "effort": "xhigh"}, {"model": "fable", "effort": "xhigh"}),
    ("Agent", "x:bakeoff-worker", {"model": "fable", "effort": "high"}, {"model": "fable", "effort": "high"}),
    ("Agent", "bakeoff-worker-2", {"model": "fable", "effort": "high"}, {"model": "fable", "effort": "high"}),
    ("Agent", "Bakeoff-Worker", {"model": "fable", "effort": "high"}, {"model": "fable", "effort": "high"}),
    ("collaborationspawn_agent", "toy_helper", {"model": "gpt-5.5", "reasoning_effort": "high"},
     {"model": "gpt-5.5", "effort": "high"}),
    ("spawn_agent", "toy_helper", {"model": "gpt-5.5"}, {"model": "gpt-5.5"}),
    ("spawn_agent", "toy_helper", {"reasoning_effort": "medium"}, {"effort": "medium"}),
])
def test_other_agent_drops_model_and_effort(tmp_path, tool, agent, fields, logged):
    codex = tool != "Agent"
    base = ({"agent_type": agent, "task_name": "A task description", "message": "Do the task", "fork_turns": True}
            if codex else {"subagent_type": agent, "description": "A task description", "prompt": "Do the task"})
    data = {"session_id": "session-123", "hook_event_name": "PreToolUse", "tool_name": tool,
            "tool_input": {**base, **fields}}
    result = run_hook(tmp_path, data)
    assert_updated(result, base)
    rows = dropped_row(result, tmp_path)
    assert len(rows) == 1
    assert rows[0]["agent"] == agent
    assert rows[0]["set"] == logged
    assert rows[0]["action"] == "dropped"


@pytest.mark.parametrize("tool, agent", [
    ("Agent", "port-coder-1"),
    ("collaborationspawn_agent", "port-coder-1"),
    ("spawn_agent", "port-coder-1"),
])
def test_other_agent_without_fields_is_silent(tmp_path, tool, agent):
    data = payload(agent) if tool == "Agent" else {
        "session_id": "session-123", "hook_event_name": "PreToolUse", "tool_name": tool,
        "tool_input": {"agent_type": agent, "task_name": "A task description", "message": "Do the task"},
    }
    result = run_hook(tmp_path, data)
    assert result.returncode == 0
    assert result.stdout == ""
    assert not read_rows(result, tmp_path / "ct" / LOG_SUFFIX)
    assert not read_rows(result, legacy_log(tmp_path))


def test_log_uses_codeteam_home_and_creates_folders(tmp_path):
    result = run_hook(tmp_path, payload("bakeoff-worker", model="fable"))
    assert result.returncode == 0
    assert_kept_row(result, tmp_path / "ct" / LOG_SUFFIX, "fable", "no effort given", "none")
    assert not any("agent-effort-guard.log" in names for _, _, names in result.files.walk(tmp_path / "home"))


def test_unset_codeteam_home_logs_in_hook_repo(tmp_path):
    copied_hooks = tmp_path / "repo" / "share" / "claude-hooks"
    result = run_hook(
        tmp_path, payload("bakeoff-worker", model="fable"),
        hook=copied_hooks / HOOK.name, codeteam_home=False,
    )
    assert result.returncode == 0
    assert_kept_row(result, tmp_path / "repo" / LOG_SUFFIX, "fable", "no effort given", "none")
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
