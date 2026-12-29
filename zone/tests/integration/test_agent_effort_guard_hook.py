# codechi:test zit
"""Run agent-effort-guard with fake ports and inspect its output and log."""
import json

import pytest

from test_agent_effort_guard_support import (HOOK, LOG_SUFFIX, assert_kept_row, assert_updated, dropped_row,
                                             legacy_log, payload, read_rows, run_hook)


@pytest.mark.parametrize("tool, agent, model, env, rule_text, fault_reason, log_blocked", [
    pytest.param("Agent", "port-coder-1", "fable", {}, None, None, False, id="claude-fable-allowed"),
    pytest.param("spawn_agent", "port-coder-1", "gpt-5.5", {}, None, None, False, id="codex-gpt-allowed"),
    pytest.param("collaborationspawn_agent", "port-coder-1", "gpt-5.5", {}, None, None, False,
                 id="collab-gpt-allowed"),
    pytest.param("Agent", "port-coder-1", "sonnet", {}, None, None, False, id="claude-sonnet-allowed"),
    pytest.param("Agent", "port-coder-1", "claude-sonnet-4-6", {}, None, None, False,
                 id="claude-sonnet-4-6-allowed"),
    pytest.param("Task", "port-coder-1", "opus", {}, None, None, False, id="claude-task-opus-allowed"),
    pytest.param("spawn_agent", "port-coder-1", "claude-sonnet-4-6", {}, "claude-sonnet-4-6 cannot run on codex",
                 "route: agent port-coder-1, model claude-sonnet-4-6, harness codex", False,
                 id="codex-claude-sonnet-route"),
    pytest.param("collaborationspawn_agent", "port-coder-1", "opus", {}, "opus cannot run on codex",
                 "route: agent port-coder-1, model opus, harness codex", False, id="collab-opus-route"),
    pytest.param("spawn_agent", "port-coder-1", "unknown-model", {}, "Default narrow excludes codex for unknown-model",
                 "manifest-narrow: agent port-coder-1, model unknown-model, harness codex", False,
                 id="codex-unknown-narrow"),
    pytest.param("collaborationspawn_agent", "port-coder-1", "unknown-model", {},
                 "Default narrow excludes codex for unknown-model",
                 "manifest-narrow: agent port-coder-1, model unknown-model, harness codex", False,
                 id="collab-unknown-narrow"),
    pytest.param("Agent", "port-coder-1", "neon-1", {}, "neon-1 cannot run on claude_code",
                 "route: agent port-coder-1, model neon-1, harness claude_code", False, id="claude-neon-route"),
    pytest.param("spawn_agent", "port-coder-1", "fable", {}, "fable cannot run on codex",
                 "route: agent port-coder-1, model fable, harness codex", False, id="codex-fable-route"),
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
    pytest.param("collaborationspawn_agent", "port-coder-1", "fable", {}, "fable cannot run on codex",
                 "route: agent port-coder-1, model fable, harness codex", False, id="collab-fable-route"),
    pytest.param("Agent", "port-coder-1", "neon-1", {}, "neon-1 cannot run on claude_code",
                 "route: agent port-coder-1, model neon-1, harness claude_code", True,
                 id="claude-neon-route-log-unwritable"),
])
def test_harness_rules(tmp_path, tool, agent, model, env, rule_text, fault_reason, log_blocked):
    from dan.failures.parse_fault_line import parse_fault_line
    from dan.model.process import Result
    from dan.paths.fault_log import fault_log_path

    base = ({"subagent_type": agent, "description": "A task description", "prompt": "Do the task"}
            if tool in ("Agent", "Task") else
            {"agent_type": agent, "task_name": "A task description", "message": "Do the task"})
    fields = {"effort" if tool in ("Agent", "Task") else "reasoning_effort": "high"}
    if model is not None:
        fields["model"] = model
    data = {"session_id": "session-123", "hook_event_name": "PreToolUse", "tool_name": tool,
            "tool_input": {**base, **fields}}
    fault_path = fault_log_path(tmp_path / "home")

    def prepare(ctx):
        ctx.ports.proc.programs[str(tmp_path / "ct/v2/bin/codeteam2")] = lambda invocation: (0.0, Result(0, b""))
        if log_blocked:
            ctx.ports.files.ensure_folder(fault_path.parent.parent)
            ctx.ports.files.write_text(fault_path.parent, "blocked")

    result = run_hook(tmp_path, data, env=env, prepare=prepare)
    assert not result.proc.processes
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


@pytest.mark.parametrize("age, seeded_reason, seeded_team, expected_count", [
    pytest.param(60, "route: agent port-coder-1, model neon-1, harness claude_code", "team-dan", 1, id="same-reason-recent"),
    pytest.param(3601, "route: agent port-coder-1, model neon-1, harness claude_code", "team-dan", 0, id="same-reason-old"),
    pytest.param(60, "different reason", "team-dan", 0, id="different-reason-recent"),
    pytest.param(60, "route: agent port-coder-1, model neon-1, harness claude_code", "team-other", 0, id="other-team-recent"),
])
def test_repeated_harness_fault_notice(tmp_path, age, seeded_reason, seeded_team, expected_count):
    from dan.failures.format_fault_line import format_fault_line
    from dan.model.fault_record import FaultRecord
    from dan.model.process import Result
    from dan.paths.env_name import env_name
    from dan.paths.fault_log import fault_log_path

    manifest = str(tmp_path / "team/manifest.toml")
    previous_folder = f"/work/{seeded_team}/previous-work"
    current_folder = "/work/team-dan/current-work"

    def prepare(ctx):
        ctx.cwd = current_folder
        ctx.ports.files.ensure_folder(tmp_path / "team")
        ctx.ports.files.write_text(manifest, '[seats]\norchestrator = "Orc-Dan"\n')
        ctx.ports.clock.sleep(10000)
        log = fault_log_path(ctx.HOME)
        ctx.ports.files.ensure_folder(log.parent)
        ctx.ports.files.append(log, format_fault_line(FaultRecord(
            ctx.ports.clock.now() - age, "hooks", "unknown", seeded_reason, previous_folder, 0.0
        )), mode=0o600, locked=True)
        ctx.ports.proc.programs[str(tmp_path / "ct/v2/bin/codeteam2")] = lambda invocation: (0.0, Result(0, b""))

    result = run_hook(tmp_path, payload("port-coder-1", model="neon-1", effort="high"), prepare=prepare,
                      env={env_name("CODETEAM_MANIFEST"): manifest})
    assert result.returncode == 2
    assert "neon-1 cannot run on claude_code" in result.stderr
    invocations = [process.invocation for process in result.proc.processes.values()]
    assert len(invocations) == expected_count
    if expected_count:
        invocation = invocations[0]
        argv = invocation.argv
        assert len(argv) == 8
        assert argv[0].endswith("v2/bin/codeteam2")
        assert list(argv[1:6]) == ["say", manifest, "general", "ccdan", "NOTE"]
        assert argv[6] == "Orc-Dan"
        assert previous_folder in argv[7]
        assert current_folder in argv[7]
        assert "route: agent port-coder-1, model neon-1, harness claude_code" in argv[7]
        assert argv[7].endswith("; owner Dan")
        assert invocation.new_session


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
