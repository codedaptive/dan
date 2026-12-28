# codechi:test zit
"""Hooks resolve configured paths against the session's home."""
import json
import os
import re
import subprocess
from pathlib import Path

import pytest


HOOKS = Path(__file__).resolve().parents[3] / "share/claude-hooks"


def _isolated_env(home):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_", "CLAUDE_"))}
    env["HOME"] = str(home)
    return env


def _run_hook(case, home):
    env = _isolated_env(home)
    hook, args, data = "", [], {}
    if case == "zone-context":
        repo = home / "devlop/team-x/workcrews/Widget/repo-Widget"
        repo.mkdir(parents=True)
        (home / "team.toml").write_text('[v2]\nidle_mode = "clear"\n')
        transcript = home / "transcript.jsonl"
        transcript.write_text(json.dumps({"type": "assistant", "message": {"usage": {
            "input_tokens": 10, "cache_read_input_tokens": 149990, "output_tokens": 0,
        }}}) + "\n")
        env.update(CODETEAM_MANIFEST="~/team.toml", CODETEAM_SWT="~/devlop/team-x/workcrews/Widget/repo-Widget",
                   CODETEAM_HOME="~/devlop/codeteam", CODETEAM_SESSION="Widget",
                   CODETEAM_ZONE="packages/Widget", CODETEAM_CTX_WINDOW="200000")
        hook, args = "zone-guard.py", ["context"]
        data = {"session_id": "test", "transcript_path": str(transcript)}
    elif case == "harness-write":
        (home / "team.toml").write_text('product = "team-x"\nworktree_root = "~/devlop/team-x"\n')
        env["CODETEAM_MANIFEST"] = "~/team.toml"
        hook = "harness-guard.py"
        data = {"tool_name": "Write", "tool_input": {"file_path": str(home / "devlop/team-x/team/roles/x.md")}}
    elif case == "agent-log":
        env["CODETEAM_HOME"] = "~/ct"
        hook = "agent-effort-guard.py"
        data = {"session_id": "test", "tool_name": "Agent", "tool_input": {
            "subagent_type": "bakeoff-worker", "model": "claude-opus-5-5", "description": "A task", "prompt": "Do it"}}
    elif case == "effort-state":
        ladders = home / ".claude/hooks/effort-ladders.json"
        ladders.parent.mkdir(parents=True)
        ladders.write_text(json.dumps({"test-role": {"fable": {"high": {"mode": "test", "text": "test"}}}}))
        env.update(CODETEAM_EFFORT_STATE="~/state", CODETEAM_EFFORT="high", CODETEAM_MODEL="fable")
        hook = "effort-mode.py"
        data = {"hook_event_name": "SessionStart", "session_id": "test", "agent_type": "test-role"}

    from types import SimpleNamespace
    from dan.hooks.session import Session
    from dan.testing.hooks import tree_inputs
    from dan.hooks.zone_guard.main import main as zone
    from dan.hooks.harness_guard.main import main as harness
    from dan.hooks.agent_effort_guard.main import main as agent
    from dan.hooks.effort_mode.main import main as effort

    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles

    ctx = Session(**tree_inputs(home, env, json.dumps(data), cwd=str(home),
                                files=FakeFiles(clock=FakeClock(), home=home)))
    try:
        if hook in ("agent-effort-guard.py", "effort-mode.py"):
            code = (agent if hook.startswith("agent") else effort)(ctx.stdin, lambda: ctx)
        else:
            code = {"zone-guard.py": zone, "harness-guard.py": harness}[hook](ctx, *args)
    except SystemExit as exc:
        code = exc.code
    return SimpleNamespace(returncode=code or 0, stdout=ctx.stdout.getvalue(),
                           stderr=ctx.stderr.getvalue(), files=ctx.ports.files)


@pytest.mark.parametrize("case", [
    pytest.param("zone-context", id="zone-context"),
    pytest.param("harness-write", id="harness-write"),
    pytest.param("agent-log", id="agent-log"),
    pytest.param("effort-state", id="effort-state"),
])
def test_hooks_resolve_paths_under_home(case, tmp_path):
    home = tmp_path
    result = _run_hook(case, home)
    files = result.files
    assert result.returncode == 0, result.stderr
    fake_home = re.compile(re.escape(str(home)) + r"(?![\w.-])")
    for forbidden in {os.environ.get("HOME", ""), "/Users/bob"} - {""}:
        assert forbidden not in fake_home.sub("", result.stdout)
        assert forbidden not in fake_home.sub("", result.stderr)
        for folder, _, names in files.walk("/"):
            for name in names:
                path = Path(folder) / name
                assert path.is_relative_to(home)
                assert forbidden not in fake_home.sub("", files.read_text(path, errors="replace")), str(path)
    assert not files.exists(home / "~")
    if case == "zone-context":
        assert "/start-clean" in result.stdout
        assert files.info(home / "devlop/team-x/workcrews/Widget/ledger/ctx-state.json").is_file
    elif case == "harness-write":
        assert '"permissionDecision": "deny"' in result.stdout
    elif case == "agent-log":
        log = home / "ct/scratchpad/usage/agent-effort-guard.log"
        assert files.info(log).is_file
        assert json.loads(files.read_text(log))["session"] == "test"
    elif case == "effort-state":
        state = home / "state/test.json"
        assert files.info(state).is_file
        assert json.loads(files.read_text(state))["level"] == "high"


@pytest.mark.parametrize("configured, base, path", [
    pytest.param(None, "home", ".local/state/ccdan/statusline/proj.jsonl", id="metrics-default"),
    pytest.param("~/metrics", "home", "metrics/proj.jsonl", id="metrics-configured"),
    pytest.param("~nosuchuser42/m", "work", "~nosuchuser42/m/proj.jsonl", id="metrics-unknown-user"),
])
def test_capture_metrics_resolves_paths_under_home(configured, base, path, tmp_path):
    home, work = tmp_path / "home", tmp_path / "work"
    home.mkdir()
    work.mkdir()
    env = _isolated_env(home)
    if configured is not None:
        env["CLAUDE_METRICS_DIR"] = configured
    subprocess.run([str(HOOKS / "capture-metrics.sh")], env=env, cwd=work,
                   input=json.dumps({"session_id": "test", "workspace": {"current_dir": str(work / "proj")}}),
                   text=True, capture_output=True)
    record = {"home": home, "work": work}[base] / path
    assert record.is_file()
    assert json.loads(record.read_text())["session_id"] == "test"
    if configured == "~/metrics":
        assert not (home / ".local/state/ccdan").exists()
    if configured == "~nosuchuser42/m":
        assert not any(p.name == "~nosuchuser42" for p in home.rglob("*"))
        assert not (home / "m").exists()
    assert not (home / "devlop").exists()
    assert not (home / "~").exists()
