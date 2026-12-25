"""Run one event with fresh ports and isolated event state."""
import json
import os
from pathlib import Path
from types import SimpleNamespace

from dan.hooks.session import Session
from dan.hooks.review_record.main import main as review_event
from dan.hooks.harness_guard.main import main as harness
from dan.hooks.zone_guard.main import main as zone
from dan.testing.hooks import tree_inputs


def run_hook(script, args=(), *, input, env, extra=None, cwd=None, configure=None):
    home = Path(env["HOME"])
    root = home.parent if script.name == "harness-guard.py" and home.name == "home" else home
    ctx = Session(**tree_inputs(root, env, input, cwd=str(cwd or home)))
    if extra:
        ctx.ports.git.config_files.update(tree_inputs(extra)["ports"].git.config_files)
    if configure:
        configure(ctx)
    try:
        if script.name == "zone-guard.py":
            status = zone(ctx, args[0])
        elif script.name == "harness-guard.py":
            status = harness(ctx)
        elif script.name == "review-record.py":
            status = review_event(ctx)
        else:
            raise ValueError(script)
    except SystemExit as stop:
        status = stop.code
    files = ctx.ports.files
    if files.exists(ctx.LOG):
        assert "error_fail_open" not in files.read_text(ctx.LOG)
    return SimpleNamespace(returncode=status or 0, stdout=ctx.stdout.getvalue(),
                           stderr=ctx.stderr.getvalue(), ctx=ctx, files=files)


def _assert_ccwuji_session(tmp_path, session, command, agent_id, expected, token="codeteam-land"):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo-Widget"
    repo.mkdir(parents=True)
    manifest = team / "team.toml"
    manifest.write_text(
        'product = "codeteam"\n'
        '[[lanes]]\nname = "Widget"\npath = "."\n'
        '[[assistants]]\nname = "Nagatha"\nagent = "integration-builder"\n'
        '[[assistants]]\nname = "Designer"\nrole = "designer"\nagent = "repo-designer"\n'
    )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(manifest), "CODETEAM_SESSION": session})
    if session == "Widget":
        env.update({"CODETEAM_ZONE": ".", "CODETEAM_SWT": str(repo)})
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    if agent_id:
        payload["agent_id"] = agent_id
    hook = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"
    result = run_hook(hook, ("pretool",), input=json.dumps(payload), env=env)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    if expected == 2:
        assert token in result.stderr


def user_ports(ctx):
    from dan.program.hooks import LocalPorts
    ctx.ports.is_user = LocalPorts({}).is_user


def director_user_ports(ctx):
    user_ports(ctx)
    ctx.ports.memory_check = lambda *args, **kwargs: None


def director_team(tmp_path, session):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo-Widget"
    repo.mkdir(parents=True)
    manifest = team / "team.toml"
    manifest.write_text(
        'product = "codeteam"\n'
        '[seats]\norchestrator = "Orc-Dan"\ndesigner = "Designer-Dan"\n'
        '[[lanes]]\nname = "Widget"\npath = "."\n'
        '[[assistants]]\nname = "Director-Dan"\nagent = "director"\n'
        '[[assistants]]\nname = "Nagatha"\nagent = "integration-builder"\n'
        '[[assistants]]\nname = "Designer-Dan"\nrole = "designer"\nagent = "repo-designer"\n'
        '[[assistants]]\nname = "Peer"\nagent = "repo-designer"\nexternal = true\n'
    )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(manifest), "CODETEAM_SESSION": session})
    if session == "Widget":
        env.update({"CODETEAM_ZONE": ".", "CODETEAM_SWT": str(repo)})
    return repo, manifest, env
