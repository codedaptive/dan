# codechi:test zit
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path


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


@pytest.mark.parametrize("case", ["loop", "charter", "effort", "harness", "provenance", "review"])
def test_codex_hook_with_seat(tmp_path, hook_env, case):
    hook_env.pop("PYTHONPATH")
    hook_env[env_name("CODETEAM_SESSION")] = "orc"
    if case == "loop":
        payload = _payload("pre-tool-use-bash")
        payload["tool_input"]["command"] = "while true; do break; done"
        args = ["shell-loop-guard.py"]
    elif case == "effort":
        payload = _payload("pre-tool-use-spawn-agent-typed")
        payload["tool_input"]["model"] = "gpt-5.5"
        args = ["agent-effort-guard.py"]
    elif case == "harness":
        payload = _payload("pre-tool-use-bash")
        payload["tool_input"]["command"] = f'touch {tmp_path}/dan-home/blocked'
        args = ["harness-guard.py"]
    elif case == "provenance":
        payload = _payload("pre-tool-use-bash")
        hook_env[env_name("CODETEAM_PROVENANCE_DEBUG")] = str(tmp_path / "provenance.jsonl")
        args = ["provenance.py"]
    elif case == "review":
        (tmp_path / "team.toml").write_text('orchestrator_owns = []\n')
        subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, env=hook_env, capture_output=True)
        transcript = tmp_path / "review.jsonl"
        transcript.write_text(json.dumps({"type": "session_meta", "payload": {"agent_path": "counted__unit_a"}}) + "\n")
        payload = {"hook_event_name": "SubagentStop", "agent_type": "change-reviewer", "cwd": str(tmp_path),
                   "agent_transcript_path": str(transcript), "last_assistant_message": "PASS"}
        args = ["review-record.py"]
    else:
        charter = tmp_path / "charter"
        charter.write_text("Charter marker 4c1d: the product's purpose.\n")
        (tmp_path / "team.toml").write_text(f'charter = {json.dumps(str(charter))}\n'
                                           '[[assistants]]\nname = "Designer"\nrole = "designer"\n'
                                           '[[assistants]]\nname = "Kong"\n')
        payload = _payload("session-start")
        payload["source"] = "compact"
        args = ["zone-guard.py", "start"]
    result = _run("codex-hook.py", args, payload, hook_env, HOOKS)
    assert (result.returncode, result.stderr) == (0, "")
    if case == "provenance":
        assert json.loads((tmp_path / "provenance.jsonl").read_text())["hook_event_name"] == "PreToolUse"
    elif case == "review":
        reviews = json.loads((tmp_path / ".git/codeteam-test-guards.json").read_text())["reviews"]
        assert [(r["unit"], r["review"], r["verdict"]) for r in reviews] == [("unit_a", "counted", "PASS")]
    else:
        output = json.loads(result.stdout)["hookSpecificOutput"]
        if case in ("loop", "harness"):
            assert output["permissionDecision"] == "deny"
        elif case == "effort":
            assert output["permissionDecision"] == "allow"
            assert output["updatedInput"] == _payload("pre-tool-use-spawn-agent-typed")["tool_input"]
        else:
            assert output["hookEventName"] == "SessionStart"
            assert charter.read_text().strip() in output["additionalContext"]


@pytest.mark.parametrize("args,fixture,missing,diagnostic,seat,log_error", [
    pytest.param(["shell-loop-guard.py"], "pre-tool-use-bash", "hooks/shell_loop_guard/main.py",
                 "dan.hooks.shell_loop_guard.main", "orc", False, id="caught-shell-loop"),
    pytest.param(["shell-loop-guard.py"], "pre-tool-use-bash", "hooks/shell_loop_guard/loops.py",
                 "dan.hooks.shell_loop_guard.loops", "orc", False, id="caught-shell-loop-loops"),
    pytest.param(["shell-loop-guard.py"], "pre-tool-use-bash",
                 ("hooks/shell_loop_guard/loops.py", "def broken(:\n    pass\n", "invalid syntax"),
                 "dan.hooks.shell_loop_guard.loops", "orc", False, id="shell-loop-parser-syntax-error"),
    pytest.param(["shell-loop-guard.py"], "pre-tool-use-bash",
                 ("hooks/shell_loop_guard/loops.py", "raise RuntimeError('parser initialization failed')\n",
                  "parser initialization failed"),
                 "dan.hooks.shell_loop_guard.loops", "orc", False, id="shell-loop-parser-init-error"),
    pytest.param(["zone-guard.py", "start"], "session-start", "hooks/zone_guard/mode_start.py",
                 "dan.hooks.zone_guard.mode_start", "orc", False, id="caught-zone-start"),
    pytest.param(["zone-guard.py", "pretool"], "pre-tool-use-bash", "hooks/zone_guard/mode_pretool.py",
                 "dan.hooks.zone_guard.mode_pretool", "orc", False, id="caught-zone-pretool"),
    pytest.param(["zone-guard.py", "subagent"], "subagent-start", "hooks/zone_guard/mode_subagent.py",
                 "dan.hooks.zone_guard.mode_subagent", "orc", False, id="caught-zone-subagent"),
    pytest.param(["zone-guard.py", "context"], "post-tool-use-bash", "hooks/zone_guard/mode_context.py",
                 "dan.hooks.zone_guard.mode_context", "orc", False, id="caught-zone-context"),
    pytest.param(["zone-guard.py", "stop"], "stop", "hooks/zone_guard/mode_stop.py",
                 "dan.hooks.zone_guard.mode_stop", "orc", False, id="caught-zone-stop"),
    pytest.param(["zone-guard.py", "subagent-stop"], "subagent-stop", "hooks/zone_guard/mode_subagent_stop.py",
                 "dan.hooks.zone_guard.mode_subagent_stop", "orc", False, id="caught-zone-subagent-stop"),
    pytest.param(["provenance.py"], "pre-tool-use-bash", "hooks/provenance/main.py",
                 "dan.hooks.provenance.main", "orc", False, id="caught-provenance"),
    pytest.param(["review-record.py"], "subagent-stop", "hooks/review_record/main.py",
                 "dan.hooks.review_record.main", "orc", False, id="caught-review-record"),
    pytest.param(["codex-thread.py"], "session-start", "hooks/codex_thread.py",
                 "dan.hooks.codex_thread", "orc", False, id="caught-thread"),
    pytest.param(["agent-effort-guard.py"], "pre-tool-use-spawn-agent", "hooks/agent_effort_guard/main.py",
                 "dan.hooks.agent_effort_guard.main", "orc", False, id="uncaught-effort"),
    pytest.param(["harness-guard.py"], "pre-tool-use-bash", "hooks/harness_guard/main.py",
                 "dan.hooks.harness_guard.main", "orc", False, id="uncaught-harness"),
    pytest.param(["shell-loop-guard.py"], "pre-tool-use-bash", "paths/env_name.py",
                 "dan.paths.env_name", "orc", False, id="dispatcher-bootstrap"),
    pytest.param(["codex-thread.py"], "session-start", "paths/env_name.py",
                 "", None, False, id="no-seat-unset-broken-bootstrap"),
    pytest.param(["codex-thread.py"], "session-start", "paths/env_name.py",
                 "", "", False, id="no-seat-empty-broken-bootstrap"),
    pytest.param(["../claude-hooks/codex-thread.py"], "session-start", "hooks/codex_thread.py",
                 "", "orc", True, id="invalid-path-broken-installation"),
    pytest.param(["does-not-exist.py"], "session-start", "hooks/codex_thread.py",
                 "", "orc", True, id="unknown-name-broken-installation"),
    pytest.param([], "session-start", "hooks/codex_thread.py",
                 "", "orc", True, id="missing-name-broken-installation"),
    pytest.param(["does-not-exist.py"], "session-start", "hooks/zone_guard/log.py",
                 "", "orc", False, id="unknown-name-broken-logger"),
    pytest.param([], "session-start", "paths/env_name.py",
                 "", "orc", False, id="missing-name-broken-bootstrap"),
    pytest.param(["../claude-hooks/codex-thread.py"], "session-start", "paths/env_name.py",
                 "", "orc", False, id="invalid-path-broken-bootstrap"),
    pytest.param(["does-not-exist.py"], "session-start", "paths/env_name.py",
                 "", "orc", False, id="unknown-name-broken-bootstrap"),
])
def test_codex_hook_import_failure_outcomes(tmp_path, hook_env, args, fixture, missing, diagnostic, seat, log_error):
    install = tmp_path / "install"
    shutil.copytree(ROOT / "lib/dan", install / "lib/dan", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "share/claude-hooks", install / "share/claude-hooks", symlinks=True)
    shutil.copytree(ROOT / "bin", install / "bin", symlinks=True)
    hooks = install / "share/claude-hooks"
    hook_env.pop("PYTHONPATH")
    hook_env[env_name("CODETEAM_SESSION")] = "orc"
    command = [sys.executable, str(hooks / "codex-hook.py")]
    start = _payload("session-start")
    start["session_id"] = "control-thread"
    control = subprocess.run([*command, "codex-thread.py"], cwd=hooks, env=hook_env,
                             input=json.dumps(start), text=True, capture_output=True, timeout=15)
    assert (control.returncode, control.stdout, control.stderr) == (0, "", "")
    record = tmp_path / "dan-home/run/ctx/team-orc.thread.json"
    assert json.loads(record.read_text())["thread_id"] == "control-thread"
    if seat is None:
        del hook_env[env_name("CODETEAM_SESSION")]
    else:
        hook_env[env_name("CODETEAM_SESSION")] = seat
    if args and args[0] == "zone-guard.py":
        hook_env[env_name("CODETEAM_ZONE")] = "alpha"
        hook_env[env_name("CODETEAM_SWT")] = str(tmp_path)
    payload = _payload(fixture)
    if fixture == "session-start":
        payload["session_id"] = "unexpected-thread"
    parser_error = "No module named" if missing == "hooks/shell_loop_guard/loops.py" else None
    if isinstance(missing, tuple):
        path, content, parser_error = missing
        (install / "lib/dan" / path).write_text(content)
    else:
        (install / "lib/dan" / missing).unlink()
    result = subprocess.run([*command, *args], cwd=hooks, env=hook_env, input=json.dumps(payload),
                            text=True, capture_output=True, timeout=15)
    if diagnostic:
        assert result.returncode == 2
        assert result.stdout == ""
        assert "import" in result.stderr.lower()
        assert diagnostic in result.stderr
        if parser_error:
            assert parser_error in result.stderr
            fault_log = fault_log_path(tmp_path)
            assert fault_log.is_file()
            lines = fault_log.read_text().splitlines()
            assert len(lines) == 1
            fault = parse_fault_line(lines[0])
            assert fault is not None
            assert fault.tool == "hooks"
            assert diagnostic in fault.reason
            assert parser_error in fault.reason
    else:
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
        assert json.loads(record.read_text())["thread_id"] == "control-thread"
        log = tmp_path / ".claude/audit/hook-events.log"
        if log_error:
            lines = log.read_text().splitlines()
            assert len(lines) == 1
            assert "error" in lines[0]
            assert "codex-hook" in lines[0]
            assert repr(args[0] if args else "") in lines[0]
        else:
            assert not log.exists()


@pytest.mark.parametrize("agent,refused", [
    pytest.param("bakeoff-worker", True, id="bakeoff-worker-refused"),
    pytest.param("toy_helper", False, id="ordinary-spawn-drops-overrides"),
])
def test_codex_hook_missing_bakeoff_module(tmp_path, hook_env, agent, refused):
    install = tmp_path / "install"
    shutil.copytree(ROOT / "lib/dan", install / "lib/dan", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "share/claude-hooks", install / "share/claude-hooks", symlinks=True)
    shutil.copytree(ROOT / "bin", install / "bin", symlinks=True)
    (install / "lib/dan/hooks/agent_effort_guard/bakeoff.py").unlink()
    hook_env.pop("PYTHONPATH")
    hook_env[env_name("CODETEAM_SESSION")] = "orc"
    payload = _payload("pre-tool-use-spawn-agent-typed")
    payload["tool_input"].update({"agent_type": agent, "model": "gpt-5.5", "reasoning_effort": "high"})
    hooks = install / "share/claude-hooks"
    result = subprocess.run([sys.executable, str(hooks / "codex-hook.py"), "agent-effort-guard.py"],
                            cwd=hooks, env=hook_env, input=json.dumps(payload),
                            text=True, capture_output=True, timeout=15)
    fault_log = tmp_path / ".local/state/code-chi/tool-faults.log"
    if refused:
        assert result.returncode == 2
        assert result.stdout == ""
        assert "import" in result.stderr.lower()
        assert "bakeoff" in result.stderr.lower()
        lines = fault_log.read_text().splitlines()
        assert len(lines) == 1
        assert json.loads(lines[0])["tool"] == "hooks"
    else:
        assert (result.returncode, result.stderr) == (0, "")
        output = json.loads(result.stdout)["hookSpecificOutput"]
        assert output["permissionDecision"] == "allow"
        assert output["updatedInput"] == {
            key: value for key, value in payload["tool_input"].items()
            if key not in ("model", "reasoning_effort")
        }
        assert not fault_log.exists()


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
