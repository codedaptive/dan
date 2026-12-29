# codechi:test zit
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from dan.paths.env_name import env_name


ROOT = Path(__file__).resolve().parents[3]
HOOKS = ROOT / "share/claude-hooks"
CASES = ROOT / "zone/tests/hook_cases/codex"
ENTRIES = [
    ("zone-guard.py", ["start"], "SessionStart", None, 10),
    ("codex-thread.py", [], "SessionStart", None, 10),
    ("zone-guard.py", ["subagent"], "SubagentStart", None, 10),
    ("zone-guard.py", ["pretool"], "PreToolUse", "^(Bash|apply_patch)$", 10),
    ("harness-guard.py", [], "PreToolUse", "^(Bash|apply_patch)$", 10),
    ("agent-effort-guard.py", [], "PreToolUse", "^(collaborationspawn_agent|spawn_agent)$", 10),
    ("provenance.py", [], "PreToolUse", "^Bash$", 10),
    ("shell-loop-guard.py", [], "PreToolUse", "^Bash$", 10),
    ("zone-guard.py", ["context"], "PostToolUse", None, 10),
    ("provenance.py", [], "PostToolUse", "^(Bash|apply_patch)$", 10),
    ("zone-guard.py", ["stop"], "Stop", None, 15),
    ("zone-guard.py", ["subagent-stop"], "SubagentStop", None, 10),
    ("review-record.py", [], "SubagentStop", None, 10),
]
FIXTURES = {
    "SessionStart": "session-start",
    "SubagentStart": "subagent-start",
    "PreToolUse": "pre-tool-use-bash",
    "PostToolUse": "post-tool-use-bash",
    "Stop": "stop",
    "SubagentStop": "subagent-stop",
}


@pytest.fixture
def hook_env(tmp_path):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CCDAN_", "CODETEAM_", "CT_", "PYTHON", "GIT_"))}
    env.update({"HOME": str(tmp_path), "PYTHONPATH": str(ROOT / "lib"),
                env_name("CODETEAM_HOME"): str(tmp_path / "dan-home"),
                env_name("CODETEAM_MANIFEST"): str(tmp_path / "team.toml")})
    return env


def _run(script, args, payload, env, cwd):
    return subprocess.run([sys.executable, str(HOOKS / script), *args], cwd=cwd, env=env,
                          input=json.dumps(payload), text=True, capture_output=True, timeout=15)


def _payload(name):
    return json.loads((CASES / f"{name}.json").read_text())


@pytest.mark.parametrize("hook,args,event,matcher,timeout", ENTRIES)
@pytest.mark.parametrize("seat", [None, ""], ids=["unset", "empty"])
def test_codex_hook_without_seat(tmp_path, hook_env, hook, args, event, matcher, timeout, seat):
    if seat is not None:
        hook_env[env_name("CODETEAM_SESSION")] = seat
    fixture = "pre-tool-use-spawn-agent" if hook == "agent-effort-guard.py" else FIXTURES[event]
    result = _run("codex-hook.py", [hook, *args], _payload(fixture), hook_env, tmp_path)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    assert not (tmp_path / "dan-home/run/ctx/team-.thread.json").exists()
    assert not (tmp_path / ".claude/audit/hook-events.log").exists()


@pytest.mark.parametrize("case", ["loop", "charter", "effort"])
def test_codex_hook_with_seat(tmp_path, hook_env, case):
    hook_env[env_name("CODETEAM_SESSION")] = "orc"
    if case == "loop":
        payload = _payload("pre-tool-use-bash")
        payload["tool_input"]["command"] = "while true; do break; done"
        args = ["shell-loop-guard.py"]
    elif case == "effort":
        payload = _payload("pre-tool-use-spawn-agent-typed")
        payload["tool_input"]["model"] = "gpt-5.5"
        args = ["agent-effort-guard.py"]
    else:
        charter = tmp_path / "charter"
        charter.write_text("Charter marker 4c1d: the product's purpose.\n")
        (tmp_path / "team.toml").write_text(f'charter = {json.dumps(str(charter))}\n'
                                           '[[assistants]]\nname = "Designer"\nrole = "designer"\n'
                                           '[[assistants]]\nname = "Kong"\n')
        payload = _payload("session-start")
        payload["source"] = "compact"
        args = ["zone-guard.py", "start"]
    result = _run("codex-hook.py", args, payload, hook_env, tmp_path)
    assert (result.returncode, result.stderr) == (0, "")
    output = json.loads(result.stdout)["hookSpecificOutput"]
    if case == "loop":
        assert output["permissionDecision"] == "deny"
    elif case == "effort":
        assert output["permissionDecision"] == "allow"
        assert output["updatedInput"] == _payload("pre-tool-use-spawn-agent-typed")["tool_input"]
    else:
        assert output["hookEventName"] == "SessionStart"
        assert charter.read_text().strip() in output["additionalContext"]


@pytest.mark.parametrize("hook", ["../zone-guard.py", "does-not-exist.py", ""],
                         ids=["outside-folder", "no-file", "missing-name"])
def test_codex_hook_invalid_name(tmp_path, hook_env, hook):
    hook_env[env_name("CODETEAM_SESSION")] = "orc"
    result = _run("codex-hook.py", [hook], _payload("session-start"), hook_env, tmp_path)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    lines = (tmp_path / ".claude/audit/hook-events.log").read_text().splitlines()
    assert len(lines) == 1
    assert "codex-hook" in lines[0]
    assert repr(hook) in lines[0]


@pytest.mark.parametrize("session_id", ["thread-123", None], ids=["session-id", "missing-session-id"])
def test_codex_thread(tmp_path, hook_env, session_id):
    hook_env[env_name("CODETEAM_SESSION")] = "orc"
    payload = _payload("session-start")
    if session_id is None:
        del payload["session_id"]
    else:
        payload["session_id"] = session_id
    result = _run("codex-thread.py", [], payload, hook_env, tmp_path)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    record = tmp_path / "dan-home/run/ctx/team-orc.thread.json"
    if session_id is None:
        assert not record.exists()
    else:
        assert json.loads(record.read_text()) == {"harness": "codex", "thread_id": "thread-123", "source": "startup"}


@pytest.mark.parametrize("script,args", [
    pytest.param("codex-hook.py", ["codex-thread.py"], id="reconstructed-dispatcher"),
    pytest.param("codex-thread.py", [], id="reconstructed-direct"),
])
def test_codex_thread_reconstructed_zone_session(tmp_path, hook_env, script, args):
    worktree = tmp_path / "workcrews/alpha/swt"
    worktree.mkdir(parents=True)
    hook_env.pop("PYTHONPATH")
    hook_env.update({env_name("CODETEAM_SESSION"): "alpha", env_name("CODETEAM_ZONE"): "alpha",
                     env_name("CODETEAM_SWT"): str(worktree)})
    payload = _payload("session-start")
    payload.update({"session_id": "01a2c17f-db54-7d20-933b-32044af1ddd0", "cwd": str(worktree),
                    "transcript_path": str(tmp_path / "rollout-2026-12-29T05-11-51-01a2c17f-db54-7d20-933b-32044af1ddd0.jsonl")})
    result = _run(script, args, payload, hook_env, HOOKS)
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""
    record = tmp_path / "workcrews/alpha/ledger/ctx-state.thread.json"
    assert json.loads(record.read_text()) == {
        "harness": "codex", "thread_id": "01a2c17f-db54-7d20-933b-32044af1ddd0", "source": "startup",
    }


def test_codex_map():
    mapping = json.loads((HOOKS / "codex-map.json").read_text())
    assert set(mapping) == {"codex", "entry", "entries", "not_mapped"}
    assert mapping["codex"] == "0.179.0"
    assert mapping["entry"] == "share/claude-hooks/codex-hook.py"
    assert mapping["entries"] == [dict(zip(("hook", "args", "event", "matcher", "timeout"), row))
                                  for row in ENTRIES]
    assert {item["hook"] for item in mapping["not_mapped"]} == {
        "effort-mode.py", "worktree-create.py", "worktree-remove.py", "capture-metrics.sh",
        "ccwuji-snapshot-run.py", "gate-push.sh",
    }
    assert len(mapping["not_mapped"]) == 6
