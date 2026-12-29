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


def run_hook(tmp_path, payload, *, hook=HOOK, codeteam_home=True, raw=False, manifest=None, seat=None,
             claude_child=None):
    from types import SimpleNamespace
    from dan.hooks.agent_effort_guard.main import main
    from dan.hooks.session import Session
    from dan.testing.hooks import hook_inputs

    env = {"HOME": str(tmp_path / "home")}
    if codeteam_home:
        env["CODETEAM_HOME"] = str(tmp_path / "ct")
    if seat is not None:
        env["CODETEAM_SESSION"] = seat
    if manifest is not None:
        env["CODETEAM_MANIFEST"] = str(tmp_path / "team.toml")
    inputs = hook_inputs(env, payload if raw else json.dumps(payload), root=hook.parents[2])
    if manifest is not None and manifest != "missing":
        inputs["ports"].files.ensure_folder(tmp_path)
        inputs["ports"].files.write_text(tmp_path / "team.toml", manifest)
    ctx = Session(**inputs)
    if claude_child is not None:
        ctx.claude_child = claude_child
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


@pytest.mark.parametrize("tool,model,manifest,seat,diagnostic", [
    ("spawn_agent", "sonnet", None, None, None),
    ("spawn_agent", "gemini-helium-high", 'harness = "codex"\n', "seat-key", None),
    ("spawn_agent", "sonnet", 'harness = "codex"\n', None, "CODETEAM_SESSION")])
def test_codex_spawn_refuses_unroutable_models(tmp_path, tool, model, manifest, seat, diagnostic):
    result = run_hook(tmp_path, {"tool_name": tool, "tool_input": {"agent_type": "worker", "model": model}},
                      manifest=manifest, seat=seat)
    assert (result.returncode, result.stdout) == (2, "")
    assert model in result.stderr and "codex" in result.stderr.lower()
    assert diagnostic is None or diagnostic in result.stderr


@pytest.mark.parametrize("tool,model,outcome", [
    ("spawn_agent", "sonnet", "started"),
    ("spawn_agent", "claude-opus-5-5", "refused"),
    ("collaborationspawn_agent", "sonnet", "unavailable"),
])
def test_codex_spawn_hands_claude_model_to_launcher(tmp_path, tool, model, outcome):
    from dataclasses import dataclass
    from functools import partial

    @dataclass(frozen=True)
    class ClaudeChildLaunch:
        started: bool
        child_id: str | None
        report_file: Path | None
        reason: str | None

    report_file = tmp_path / "reports" / "child-42.md"
    reason = "routing policy refused this child" if outcome == "refused" else "claude unavailable"
    launch_result = (ClaudeChildLaunch(True, "child-42", report_file, None) if outcome == "started"
                     else ClaudeChildLaunch(False, None, None, reason))
    team = object()
    calls = []

    def launch_claude_child(team, parent_seat: str, model: str, prompt: str, cwd: Path, deadline=None) -> ClaudeChildLaunch:
        calls.append((team, parent_seat, model, prompt, cwd))
        return launch_result

    cwd = tmp_path / "project folder"
    data = {"tool_name": tool, "cwd": str(cwd), "tool_input": {
        "agent_type": "worker", "model": model, "message": "Investigate the issue",
    }}
    result = run_hook(tmp_path, data, manifest='harness = "codex"\n', seat="seat-key",
                      claude_child=partial(launch_claude_child, team))
    assert calls == [(team, "seat-key", model, "Investigate the issue", cwd)]
    assert (result.returncode, result.stdout) == (2, "")
    assert (f"started as claude -p: child child-42, report file {report_file}" if outcome == "started"
            else reason) in result.stderr


@pytest.mark.parametrize("parent,model,prompt", [
    ("seat-key", "sonnet", "Investigate the issue"),
], ids=["probe-deadline"])
def test_claude_child_forwards_probe_deadline(tmp_path, monkeypatch, parent, model, prompt):
    import os
    import dan.team.team_claude_child as launcher
    from dan.program.hooks import LocalPorts
    from dan.testing.program_tools import tool_environment

    repo = tmp_path / "sample repo"
    (repo / ".git").mkdir(parents=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo_name = "scratch"\nbase = "main"\nrepo = {json.dumps(str(repo))}\n'
                        f'worktree_root = {json.dumps(str(tmp_path))}\n')
    env = dict(HOME=str(tmp_path), **tool_environment(tmp_path), CODETEAM_MANIFEST=str(manifest),
               GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file", PYTHONNOUSERSITE="1")
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "CT_", "GIT_", "HERDR_")):
            monkeypatch.delenv(key)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.chdir(repo)
    captured = []

    def launch_claude_child(team, parent_seat, model, prompt, cwd, deadline=None):
        captured.append((parent_seat, model, prompt, cwd, deadline))

    monkeypatch.setattr(launcher, "launch_claude_child", launch_claude_child)
    LocalPorts(env).claude_child(parent, model, prompt, repo)
    assert len(captured) == 1
    assert captured[0][:4] == (parent, model, prompt, repo)
    assert captured[0][4] == 8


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


@pytest.mark.parametrize("manifest,tool,model,outcome,expected_text", [
    ('harness = "claude"\n', "collaborationspawn_agent", "sonnet", "refuse", ("codex", "sonnet")),
    ('harness = "agy"\n', "spawn_agent", "opus", "refuse", ("codex", "opus")),
    ('harness = "grok"\n', "collaborationspawn_agent", "claude-opus-5-5", "refuse", ("codex", "claude-opus-5-5")),
    ('harness = "codex"\n', "Agent", "claude-opus-5-5", "drop", ()),
    ('harness = "codex"\n', "Task", "sonnet", "drop", ()),
    ('harness = "claude"\n', "Agent", "claude-opus-5-5", "drop", ()),
    (None, "Agent", "claude-opus-5-5", "drop", ()),
    ('harness = "agy"\n', "Agent", "claude-opus-5-5", "pass", ()),
    ('harness = "grok"\n', "Task", "sonnet", "pass", ()),
    ('harness = "agy"\n', "spawn_agent", "gpt-6.3-astra", "pass", ()),
    ('harness = "grok"\n', "collaborationspawn_agent", "gpt-6.3-astra", "pass", ()),
    ('harness = "claude"\n[[lanes]]\nname = "seat-key"\nharness = "agy"\n',
     "Agent", "claude-opus-5-5", "pass", ()),
    ('harness = "agy"\n[[lanes]]\nname = "seat-key"\nharness = "claude"\n',
     "Agent", "claude-opus-5-5", "drop", ()),
    ('harness = "mystery"\n', "spawn_agent", "gpt-6.3-astra", "refuse", ("mystery", "seat-key")),
    ('harness = "mystery"\n', "Agent", "claude-opus-5-5", "deny", ("mystery", "seat-key")),
    ('harness = "claude"\n[[lanes]]\nname = "seat-key"\nharness = "mystery"\n',
     "Agent", "claude-opus-5-5", "deny", ("mystery", "seat-key")),
    ("missing", "spawn_agent", "gpt-6.3-astra", "refuse", ("team.toml", "seat-key")),
    ("missing", "Agent", "claude-opus-5-5", "deny", ("team.toml", "seat-key")),
    ('harness = [\n', "Agent", "claude-opus-5-5", "deny", ("team.toml", "seat-key")),
    ('harness = [\n', "spawn_agent", "claude-opus-5-5", "refuse", ("codex", "claude-opus-5-5", "team.toml", "seat-key")),
    ('harness = "claude"\nlanes = ["broken"]\n', "Agent", "claude-opus-5-5", "deny", ("seat-key",)),
    (('harness = "claude"\n', None), "Agent", "claude-opus-5-5", "drop", ()),
    pytest.param(("missing", None), "Agent", "claude-opus-5-5", "deny", ("team harness", "team.toml"), id="unreadable-team-harness-no-session"),
])
def test_main_harness_routing(tmp_path, manifest, tool, model, outcome, expected_text):
    seat = "seat-key"
    if isinstance(manifest, tuple):
        manifest, seat = manifest
    is_spawn = tool in ("spawn_agent", "collaborationspawn_agent")
    agent_key = "agent_type" if is_spawn else "subagent_type"
    inp = {agent_key: "worker", "model": model, "effort": "high"}
    data = {"tool_name": tool, "session_id": "session-123", "tool_input": inp}
    result = run_hook(tmp_path, data, manifest=manifest, seat=seat)
    if outcome == "refuse":
        assert result.returncode == 2
        assert result.stdout == ""
        for text in expected_text:
            assert text in result.stderr
        assert not dropped_row(result, tmp_path)
    elif outcome == "deny":
        assert result.returncode == 0
        output = json.loads(result.stdout)["hookSpecificOutput"]
        assert output["permissionDecision"] == "deny"
        reason = output["permissionDecisionReason"]
        for text in expected_text:
            assert text in reason
        if seat is None:
            assert "seat ''" not in reason
        assert not dropped_row(result, tmp_path)
    elif outcome == "pass":
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
        assert not dropped_row(result, tmp_path)
    else:
        assert_updated(result, {agent_key: "worker"})
        rows = dropped_row(result, tmp_path)
        assert len(rows) == 1
        assert rows[0]["action"] == "dropped"
        assert rows[0]["set"] == {"model": model, "effort": "high"}
