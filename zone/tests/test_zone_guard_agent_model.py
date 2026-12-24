# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.hooks.agent_effort_guard.main import main
from dan.hooks.session import Session
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("agent,project,user,override,routing,tool_model,reason", [
    ("worker", "gemini-4-neon-high", None, None, False, None, "model not allowed in this harness"),
    ("worker", None, "gemini-4-neon-high", None, False, None, "model not allowed in this harness"),
    ("worker", "gpt-6.3-astra", "gemini-4-neon-high", None, False, None, None),
    ("worker", "claude-opus-5-5", None, None, False, None, None),
    ("worker", "gemini-4-neon-high", None, None, True, None, "only an explicit approved GPT model is allowed"),
    ("worker", "claude-opus-5-5", None, None, True, None,
     "only an explicit approved GPT model is allowed ([routing] families)"),
    ("security-reviewer", "gpt-6.3-astra", None, None, True, None, "this role requires agy ([routing] agy_roles)"),
    ("worker", "gpt-6.3-astra(medium)[1m]", None, None, True, None, None),
    ("worker", "gpt-6.3-astra", None, "gemini-helium-high", False, None, "model not allowed in this harness"),
    ("worker", "gemini-helium-high", None, "gpt-6.3-astra", False, None, None),
    ("bakeoff-worker", None, None, None, False, "gemini-4-neon-high", "model not allowed in this harness"),
    ("bakeoff-worker", None, None, None, True, "claude-opus-5-5",
     "only an explicit approved GPT model is allowed ([routing] families)"),
    ("bakeoff-worker", None, None, None, False, "claude-opus-5-5", None),
    ("bakeoff-worker", None, None, "gemini-4-neon-high", False, "claude-opus-5-5", "model not allowed in this harness"),
    ("bakeoff-worker", None, None, "claude-opus-5-5", False, "gemini-4-neon-high", None),
    ("bakeoff-worker", "gemini-4-neon-high", None, None, False, "", "model not allowed in this harness"),
    ("x:worker", None, None, "gemini-4-neon-high", False, None, "model not allowed in this harness"),
    ("worker", None, None, None, False, None, None),
    ("worker", "", None, None, False, None, None),
    ("worker", "inherit", None, None, False, None, None),
])
def test_model_at_agent_start(agent, project, user, override, routing, tool_model, reason):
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
