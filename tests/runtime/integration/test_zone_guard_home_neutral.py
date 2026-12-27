# codechi:test zit
"""Hooks resolve configured paths against the session's home."""
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
import pwd
from pathlib import Path

import pytest


HOOKS = Path(__file__).resolve().parents[3] / "share/claude-hooks"


def _run_hook(case, home):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_", "CLAUDE_"))}
    env["HOME"] = str(home)
    hook, args, data = "", [], {}
    if case == "zone-context":
        repo = home / "devlop/team-x/workcrews/Widget/repo-Widget"
        repo.mkdir(parents=True)
        (home / "team.toml").write_text('[v2]\nidle_mode = "clear"\n')
        transcript = home / "transcript.jsonl"
        transcript.write_text(json.dumps({"type": "assistant", "message": {"usage": {
            "input_tokens": 10, "cache_read_input_tokens": 149990, "output_tokens": 0,
        }}}) + "\n")
        env.update(**{env_name('CODETEAM_MANIFEST'): "~/team.toml"}, **{env_name('CODETEAM_SWT'): "~/devlop/team-x/workcrews/Widget/repo-Widget"},
                   **{env_name('CODETEAM_HOME'): "~/devlop/codeteam"}, **{env_name('CODETEAM_SESSION'): "Widget"},
                   **{env_name('CODETEAM_ZONE'): "packages/Widget"}, **{env_name('CODETEAM_CTX_WINDOW'): "200000"})
        hook, args = "zone-guard.py", ["context"]
        data = {"session_id": "test", "transcript_path": str(transcript)}
    elif case == "harness-write":
        (home / "team.toml").write_text('product = "team-x"\nworktree_root = "~/devlop/team-x"\n')
        env[env_name('CODETEAM_MANIFEST')] = "~/team.toml"
        hook = "harness-guard.py"
        data = {"tool_name": "Write", "tool_input": {"file_path": str(home / "devlop/team-x/team/roles/x.md")}}
    elif case.startswith("metrics-"):
        hook = "capture-metrics.sh"
        if case == "metrics-configured":
            env["CLAUDE_METRICS_DIR"] = "~/metrics"
        data = {"session_id": "test", "workspace": {"current_dir": str(home / "proj")}}
    elif case == "agent-log":
        env[env_name('CODETEAM_HOME')] = "~/ct"
        hook = "agent-effort-guard.py"
        data = {"session_id": "test", "tool_name": "Agent", "tool_input": {
            "subagent_type": "bakeoff-worker", "model": "fable", "description": "A task", "prompt": "Do it"}}
    elif case == "effort-state":
        ladders = home / ".claude/hooks/effort-ladders.json"
        ladders.parent.mkdir(parents=True)
        ladders.write_text(json.dumps({"test-role": {"fable": {"high": {"mode": "test", "text": "test"}}}}))
        env.update(**{env_name('CODETEAM_EFFORT_STATE'): "~/state"}, **{env_name('CODETEAM_EFFORT'): "high"}, **{env_name('CODETEAM_MODEL'): "fable"})
        hook = "effort-mode.py"
        data = {"hook_event_name": "SessionStart", "session_id": "test", "agent_type": "test-role"}

    from types import SimpleNamespace
    from dan.hooks.session import Session
    from dan.testing.hooks import tree_inputs
    from dan.hooks.zone_guard.main import main as zone
    from dan.hooks.harness_guard.main import main as harness
    from dan.hooks.agent_effort_guard.main import main as agent
    from dan.hooks.effort_mode.main import main as effort
    from dan.hooks.metrics import capture

    ctx = Session(**tree_inputs(home, env, json.dumps(data), cwd=str(home)))
    try:
        if hook == "capture-metrics.sh":
            folder = ctx.expand(env.get("CLAUDE_METRICS_DIR", "~/devlop/ddfactory/control/gauntlet/statusline"))
            ctx.output(capture(ctx.stdin, ctx.ports.files, ctx.ports.clock, folder, ctx.cwd))
            code = 0
        elif hook in ("agent-effort-guard.py", "effort-mode.py"):
            code = (agent if hook.startswith("agent") else effort)(ctx.stdin, lambda: ctx)
        else:
            code = {"zone-guard.py": zone, "harness-guard.py": harness}[hook](ctx, *args)
    except SystemExit as exc:
        code = exc.code
    return SimpleNamespace(returncode=code or 0, stdout=ctx.stdout.getvalue(),
                           stderr=ctx.stderr.getvalue(), files=ctx.ports.files)


@pytest.mark.parametrize("suffix,quote,climbs_out", [
    pytest.param("../../x", "", True, id="climbs-out"),
    pytest.param("../../x", '"', True, id="climbs-out-quoted"),
    pytest.param("a/../b", "", False, id="stays-inside"),
])
def test_without_home_keeps_a_path_that_climbs_out(tmp_path, without_home, suffix, quote, climbs_out):
    real = tmp_path / "realhome"
    home = real / "tmp" / "h"
    result = without_home(f"{quote}{home}/{suffix}{quote}", home)
    if climbs_out:
        assert str(real / "x") in result
    else:
        assert str(home) not in result
        assert str(real) not in result


def _forbidden_homes() -> set[str]:
    homes = {os.environ.get("HOME", "")}
    try:
        homes.add(pwd.getpwuid(os.getuid()).pw_dir)
    except KeyError:
        pass
    return homes - {"", "/"}


@pytest.mark.parametrize("case", [
    pytest.param("zone-context", id="zone-context"),
    pytest.param("harness-write", id="harness-write"),
    pytest.param("metrics-default", id="metrics-default"),
    pytest.param("metrics-configured", id="metrics-configured"),
    pytest.param("agent-log", id="agent-log"),
    pytest.param("effort-state", id="effort-state"),
])
def test_hooks_resolve_paths_under_home(case, tmp_path, without_home):
    home = tmp_path
    result = _run_hook(case, home)
    files = result.files
    assert result.returncode == 0, result.stderr
    for forbidden in _forbidden_homes():
        assert forbidden not in without_home(result.stdout, home)
        assert forbidden not in without_home(result.stderr, home)
        for folder, _, names in files.walk("/"):
            for name in names:
                path = Path(folder) / name
                assert path.is_relative_to(home)
                assert forbidden not in without_home(files.read_text(path, errors="replace"), home), str(path)
    assert not files.exists(home / "~")
    if case == "zone-context":
        assert "/start-clean" in result.stdout
        assert files.info(home / "devlop/team-x/workcrews/Widget/ledger/ctx-state.json").is_file
    elif case == "harness-write":
        assert '"permissionDecision": "deny"' in result.stdout
    elif case.startswith("metrics-"):
        directory = (home / "metrics" if case == "metrics-configured" else
                     home / "devlop/ddfactory/control/gauntlet/statusline")
        record = directory / "proj.jsonl"
        assert files.info(record).is_file
        assert json.loads(files.read_text(record))["session_id"] == "test"
    elif case == "agent-log":
        log = home / "ct/scratchpad/usage/agent-effort-guard.log"
        assert files.info(log).is_file
        assert json.loads(files.read_text(log))["session"] == "test"
    elif case == "effort-state":
        state = home / "state/test.json"
        assert files.info(state).is_file
        assert json.loads(files.read_text(state))["level"] == "high"
