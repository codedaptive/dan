# codechi:test zit
"""Run agent-effort-guard with fake ports and read its output and log."""
import json
from pathlib import Path

from dan.paths.env_name import env_name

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
