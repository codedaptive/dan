# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.hooks.agent_effort_guard.main import main
from dan.hooks.session import Session
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("tool,model", [
    ("spawn_agent", "claude-opus-5-5"),
    ("collaborationspawn_agent", "claude-sonnet-5"),
])
def test_codex_spawn_refuses_claude_models(tool, model):
    data = {"tool_name": tool, "tool_input": {"agent_type": "worker", "model": model}}
    ctx = Session(**hook_inputs({"CODETEAM_HOME": "/ct"}, json.dumps(data)))
    assert main(ctx.stdin, lambda: ctx) == 2
    assert model in ctx.stderr.getvalue()
    assert "codex" in ctx.stderr.getvalue().lower()
    assert ctx.stdout.getvalue() == ""


@pytest.mark.parametrize("agent,project,user,override,routing,tool_model,reason,source", [
    ("worker", "gemini-4-neon-high", None, None, False, None, "model not allowed in this harness", "/work/.claude/agents/worker.md"),
    ("worker", None, "gemini-4-neon-high", None, False, None, "model not allowed in this harness", "/home/.claude/agents/worker.md"),
    ("worker", "gpt-6.3-astra", "gemini-4-neon-high", None, False, None, None, None),
    ("worker", "claude-opus-5-5", None, None, False, None, None, None),
    ("worker", "gpt-6.3-astra", None, "gpt-6.3-astra", False, "claude-opus-5-5", None, None),
    ("worker", "gemini-4-neon-high", None, None, True, "gpt-6.3-astra", "only an explicit approved GPT model is allowed", "/work/.claude/agents/worker.md"),
    ("worker", "claude-opus-5-5", None, None, True, "gpt-6.3-astra",
     "only an explicit approved GPT model is allowed ([routing] families)", "/work/.claude/agents/worker.md"),
    ("security-reviewer", "gpt-6.3-astra", None, None, True, "gpt-6.3-astra", "this role requires agy ([routing] agy_roles)", "the call's model"),
    ("worker", "gpt-6.3-astra(medium)[1m]", None, None, True, None,
     "only an explicit approved GPT model is allowed ([routing] families)", "the call's model"),
    ("worker", "gpt-6.3-astra", None, "gemini-helium-high", False, None, "model not allowed in this harness", "CLAUDE_CODE_SUBAGENT_MODEL"),
    ("worker", "gemini-helium-high", None, "gpt-6.3-astra", False, None, "model not allowed in this harness", "/work/.claude/agents/worker.md"),
    ("bakeoff-worker", None, None, None, False, "gemini-4-neon-high", "model not allowed in this harness", "the call's model"),
    ("bakeoff-worker", None, None, None, True, "claude-opus-5-5",
     "only an explicit approved GPT model is allowed ([routing] families)", "the call's model"),
    ("bakeoff-worker", None, None, None, False, "claude-opus-5-5", None, None),
    ("bakeoff-worker", None, None, "claude-opus-5-5", False, "claude-sonnet-5", "would compare the wrong model", "claude-sonnet-5"),
    ("bakeoff-worker", None, None, "claude-opus-5-5", False, "claude-opus-5-5", None, None),
    ("bakeoff-worker", None, None, "gemini-4-neon-high", False, "claude-opus-5-5", "model not allowed in this harness", "CLAUDE_CODE_SUBAGENT_MODEL"),
    ("bakeoff-worker", None, None, "claude-opus-5-5", False, "gemini-4-neon-high", "model not allowed in this harness", "the call's model"),
    ("bakeoff-worker", "gemini-4-neon-high", None, None, False, "", "model not allowed in this harness", "/work/.claude/agents/bakeoff-worker.md"),
    ("x:worker", None, None, "gemini-4-neon-high", False, None, "model not allowed in this harness", "CLAUDE_CODE_SUBAGENT_MODEL"),
    ("worker", "gemini-helium-high", None, "gemini-4-neon-high", False, "gemini-4-neon-high", "model not allowed in this harness", "CLAUDE_CODE_SUBAGENT_MODEL"),
    ("worker", "gemini-helium-high", None, "gpt-6.3-astra", False, "gemini-4-neon-high", "model not allowed in this harness", "the call's model"),
    ("worker", None, None, None, False, None, None, None),
    ("worker", "", None, None, False, None, None, None),
    ("worker", "inherit", None, None, False, None, None, None),
])
def test_model_at_agent_start(agent, project, user, override, routing, tool_model, reason, source):
    env = {"CODETEAM_HOME": "/ct"}
    if override is not None:
        env["CLAUDE_CODE_SUBAGENT_MODEL"] = override
    if routing:
        env["CODETEAM_MANIFEST"] = "/team/manifest.toml"
    inp = {"subagent_type": agent, "model": "claude-opus-5-5" if tool_model is None else tool_model, "effort": "high"}
    data = {"tool_name": "Agent", "session_id": "session-123", "cwd": "/work", "tool_input": inp}
    args = hook_inputs(env, json.dumps(data), cwd="/other")
    files = args["ports"].files
    for folder, model in ((Path("/work/.claude/agents"), project), (Path("/home/.claude/agents"), user)):
        if model is not None:
            files.ensure_folder(folder)
            files.write_text(folder / f"{agent}.md",
                             f"---\nname: {agent}\n" + (f"model: {model}\n" if model else "") + "---\n")
    if routing:
        files.ensure_folder("/team")
        files.write_text("/team/manifest.toml", '[routing]\nfamilies = ["gpt", "agy"]\n'
                         'agy_roles = ["request-lead-neon", "port-coder-neon", "security-reviewer"]\n'
                         'agy_role_model = "gemini-4-neon-high"\nfallback_families = ["gpt"]\n')
    ctx = Session(**args)
    assert main(ctx.stdin, lambda: ctx) == 0
    if reason:
        assert ctx.stdout.getvalue()
        output = json.loads(ctx.stdout.getvalue())["hookSpecificOutput"]
        assert output["permissionDecision"] == "deny"
        assert reason in output["permissionDecisionReason"]
        assert source in output["permissionDecisionReason"]
        if reason == "would compare the wrong model":
            assert override in output["permissionDecisionReason"]
    elif agent == "bakeoff-worker":
        assert ctx.stdout.getvalue() == ""
        rows = files.read_text("/ct/scratchpad/usage/agent-effort-guard.log").splitlines()
        assert len(rows) == 1
        assert json.loads(rows[0])["action"] == "kept"
    else:
        output = json.loads(ctx.stdout.getvalue())["hookSpecificOutput"]
        assert output["permissionDecision"] == "allow"
        assert output["updatedInput"] == {"subagent_type": agent}
        rows = files.read_text("/ct/scratchpad/usage/agent-effort-guard.log").splitlines()
        assert len(rows) == 1
        assert json.loads(rows[0])["action"] == "dropped"


@pytest.mark.parametrize("config,record,model,decision,source", [
    ("/custom", "example", "gemini-4-neon-high", "deny", "/installed/agents/worker.md"),
    ("/custom", "example", "gpt-6.3-astra", "allow", None),
    (None, "example", "gemini-4-neon-high", "deny", "/installed/agents/worker.md"),
    (None, None, None, "deny", "plugin 'example'"),
    (None, "other", None, "deny", "plugin 'example'"),
    (None, "example", None, "deny", "plugin 'example'"),
    (None, "example", b"---\nmodel: \xff\n---\n", "deny", "plugin 'example'"),
])
def test_plugin_agent_model(config, record, model, decision, source):
    env = {"CODETEAM_HOME": "/ct"}
    if config:
        env["CLAUDE_CONFIG_DIR"] = config
    inp = {"subagent_type": "example:worker", "model": "claude-opus-5-5", "effort": "high"}
    args = hook_inputs(env, json.dumps({"tool_name": "Agent", "cwd": "/work", "tool_input": inp}))
    files = args["ports"].files
    if record:
        folder = Path(config or "/home/.claude") / "plugins"
        files.ensure_folder(folder)
        files.write_text(folder / "installed_plugins.json", json.dumps({"plugins": {
            f"{record}@market": [{"installPath": "/installed"}],
        }}))
    if model:
        files.ensure_folder("/installed/agents")
        if isinstance(model, bytes):
            files.write_atomic("/installed/agents/worker.md", model)
        else:
            files.write_text("/installed/agents/worker.md", f"---\nmodel: {model}\n---\n")
    ctx = Session(**args)
    assert main(ctx.stdin, lambda: ctx) == 0
    output = json.loads(ctx.stdout.getvalue())["hookSpecificOutput"]
    assert output["permissionDecision"] == decision
    if source:
        assert source in output["permissionDecisionReason"]
    else:
        assert output["updatedInput"] == {"subagent_type": "example:worker"}
