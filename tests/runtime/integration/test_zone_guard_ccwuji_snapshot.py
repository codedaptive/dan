import json
import os
from pathlib import Path

import pytest

from dan.hooks.session import Session
from dan.hooks.snapshot import run
from dan.testing.hooks import hook_inputs
from dan.model.process import Result
from test_zone_guard_run_hook import run_hook


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


def _environment(tmp_path):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    team.mkdir(parents=True)
    manifest = team / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_SWT": str(team / "workcrews/zone/swt"),
                "CODETEAM_SESSION": "zone", "CODETEAM_ZONE": "zone", "CODETEAM_OWNS": "zone",
                "CODETEAM_HOME": str(home / "devlop/codeteam"), "CODETEAM_MANIFEST": str(manifest)})
    transcript = home / "transcript.jsonl"
    transcript.write_text('{}\n')
    return home, team, manifest, env, transcript


def _folder(tmp_path, team, scenario, kind, zone):
    folder = team / {"zone": "workcrews/zone/swt", "attempt": "attempts/try-1",
                     "other": "wo/other/request-two", "plain": "plain"}.get(
        scenario, "wo/zone/request-one")
    folder.mkdir(parents=True)
    if kind:
        gitdir = team / f"gitdir-{scenario}"
        gitdir.mkdir()
        (folder / ".git").write_text(f"gitdir: {gitdir}\n")
        (gitdir / "wuji-folder.json").write_text(json.dumps({"kind": kind, "zone": zone}))
    return folder


@pytest.mark.parametrize("mode,scenario,kind,zone,active", [
    pytest.param("stop", "request", "request", "zone", False, id="own-request"),
    pytest.param("stop", "subfolder", "request", "zone", False, id="request-subfolder"),
    pytest.param("stop", "attempt", "attempt", "zone", False, id="own-attempt"),
    pytest.param("stop", "active", "request", "zone", True, id="stop-active"),
    pytest.param("stop", "failure", "request", "zone", False, id="failure-launch"),
    pytest.param("stop", "absent-history", "request", "zone", False, id="absent-history"),
    pytest.param("subagent-stop", "request", "request", "zone", False, id="subagent-own-request"),
    pytest.param("subagent-stop", "attempt", "attempt", "zone", False, id="subagent-own-attempt"),
    pytest.param("subagent-stop", "subfolder", "request", "zone", False, id="subagent-request-subfolder"),
    pytest.param("subagent-stop", "earlier-elsewhere", "request", "zone", False, id="subagent-last-cwd"),
])
def test_stop_ccwuji_snapshot(tmp_path, mode, scenario, kind, zone, active):
    home, team, manifest, env, transcript = _environment(tmp_path)
    if scenario == "absent-history":
        manifest.write_text("[land]\n")
    folder = _folder(tmp_path, team, scenario, kind, zone)
    cwd = folder / "child" if scenario == "subfolder" else folder
    cwd.mkdir(exist_ok=True)
    env["CODETEAM_CCWUJI"] = str(tmp_path / "ccwuji")
    payload = None
    if mode == "subagent-stop":
        agent_transcript = team / "agent.jsonl"
        (team / "workcrews/zone/swt").mkdir(parents=True)
        records = ([{"cwd": str(team / "elsewhere")}] if scenario == "earlier-elsewhere" else [])
        records.extend([{"cwd": str(cwd)}, {"type": "assistant"}])
        agent_transcript.write_text("".join(json.dumps(row) + "\n" for row in records))
        payload = {"cwd": str(team / "workcrews/zone/swt"), "agent_transcript_path": str(agent_transcript),
                   "transcript_path": str(transcript), "stop_hook_active": False,
                   "hook_event_name": "SubagentStop"}
    if payload is None:
        payload = {"transcript_path": str(transcript), "cwd": str(cwd), "stop_hook_active": active}
    result = run_hook(HOOK, (mode,), input=json.dumps(payload), env=env, configure=_runner)
    assert result.returncode == 0
    if mode == "subagent-stop":
        assert result.stdout == ""
    else:
        assert not result.stdout.strip() or json.loads(result.stdout).get("decision") != "block"
    ctx = result.ctx
    proc = ctx.ports.proc
    child, = proc.processes.values()
    invocation = child.invocation
    assert invocation.new_session
    assert invocation.cwd == str(folder)
    assert invocation.argv == (ctx.python, str(ctx.root / "share/claude-hooks/ccwuji-snapshot-run.py"), ctx.CCWUJI)
    assert child.ends > ctx.ports.clock.monotonic()


@pytest.mark.parametrize("response,reason", [
    pytest.param(Result(0), None, id="success"),
    pytest.param(Result(3), "3 in /request: ", id="snapshot-fails"),
    pytest.param(Result(4, b"refused\n\n", b"  \n"), "4 in /request: refused", id="stdout-fallback"),
    pytest.param(Result(5, b"out", b"a\nlast\n"), "5 in /request: last", id="last-stderr"),
    pytest.param(None, "cannot start in /request: cannot start ['ccwuji', 'snapshot', '--actor', "
                       "'codeteam-zone-guard']", id="missing-executable"),
])
def test_snapshot_child_log(response, reason):
    ctx = Session(**hook_inputs({"CODETEAM_SESSION": "zone", "CODETEAM_ZONE": "zone"}, cwd="/request"))
    proc = ctx.ports.proc
    if response is not None:
        proc.programs[ctx.CCWUJI] = lambda call: (0, response)
    run(proc, lambda: ctx, ctx.CCWUJI)
    if response is None:
        assert not proc.processes
    else:
        snapshot, = proc.processes.values()
        assert snapshot.invocation.cwd == "/request"
        assert snapshot.invocation.argv == (ctx.CCWUJI, "snapshot", "--actor", "codeteam-zone-guard")
    if reason is None:
        assert not ctx.ports.files.exists(ctx.LOG)
    else:
        assert ctx.ports.files.read_text(ctx.LOG) == (
            "1970-01-01T00:00:00Z | zone-guard | lane=zone | zone=zone | result=ccwuji_snapshot_failed | "
            f"{reason}\n")


def _runner(ctx):
    ctx.ports.proc.programs[ctx.python] = lambda call: (10, Result(0))


@pytest.mark.parametrize("mode,scenario,kind,zone", [
    pytest.param("stop", "zone", "zone", "zone", id="own-zone"),
    pytest.param("stop", "other", "request", "other", id="other-lane"),
    pytest.param("stop", "plain", None, None, id="plain-folder"),
    pytest.param("subagent-stop", "zone", "zone", "zone", id="subagent-own-zone"),
    pytest.param("subagent-stop", "other", "request", "other", id="subagent-other-lane"),
    pytest.param("subagent-stop", "plain", None, None, id="subagent-plain-folder"),
    pytest.param("subagent-stop", "no-cwd", None, None, id="subagent-no-cwd"),
    pytest.param("subagent-stop", "missing-transcript", None, None, id="subagent-missing-transcript"),
])
def test_stop_ccwuji_snapshot_not_started(tmp_path, mode, scenario, kind, zone):
    _, team, _, env, transcript = _environment(tmp_path)
    folder = _folder(tmp_path, team, scenario, kind, zone) if scenario not in ("no-cwd", "missing-transcript") else None
    payload = {"transcript_path": str(transcript), "cwd": str(folder), "stop_hook_active": False}
    if mode == "subagent-stop":
        request = _folder(tmp_path, team, "request", "request", "zone")
        agent_transcript = team / "agent.jsonl"
        if scenario != "missing-transcript":
            agent_transcript.write_text(json.dumps({"cwd": str(folder)} if folder else {"type": "assistant"}) + "\n")
        payload.update({"cwd": str(request), "agent_transcript_path": str(agent_transcript),
                        "hook_event_name": "SubagentStop"})
    result = run_hook(HOOK, (mode,), input=json.dumps(payload), env=env, configure=_runner)
    assert result.returncode == 0
    if mode == "subagent-stop":
        assert result.stdout == ""
    else:
        assert not result.stdout.strip() or json.loads(result.stdout).get("decision") != "block"
    assert not result.ctx.ports.proc.processes


def test_stop_ccwuji_snapshot_real(tmp_path):
    """One program case from the Stop entry to the detached child and a real Wuji ref."""
    import shutil
    import subprocess
    import sys
    import time

    candidate = shutil.which("ccwuji")
    if not candidate or not Path(candidate).is_file():
        pytest.skip("ccwuji is not on PATH")
    home, team, _, env, transcript = _environment(tmp_path)
    for key in ("CONFIG", "STATE", "CACHE"):
        env[f"XDG_{key}_HOME"] = str(tmp_path / key.lower())
    # Wuji's git reads the identity from config, not GIT_AUTHOR_*/GIT_COMMITTER_*: without it snapshot exits 5.
    gitconfig = tmp_path / "gitconfig"
    gitconfig.write_text("[user]\n\tname = Test\n\temail = test@example.invalid\n")
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(gitconfig),
                "CODETEAM_CCWUJI": str(candidate)})
    repo = team / "repo"
    repo.mkdir()
    folder = team / "workcrews/zone/swt"
    folder.parent.mkdir(parents=True)

    def run(*args):
        result = subprocess.run(args, cwd=repo, env=env, text=True, capture_output=True)
        assert result.returncode == 0, (result.stdout, result.stderr)
        return result

    run("git", "init", "-b", "main")
    (repo / "zone").mkdir()
    (repo / "zone/file.txt").write_text("base\n")
    run("git", "add", ".")
    run("git", "commit", "-m", "base")
    run(str(candidate), "init", "--actor", "test", "--origin", "main", "--integration", "integration",
        "--remote", "origin", "--floor-bytes", "0", "--zone", "zone=zone", "--require-none", "--save-refuse-none")
    run(str(candidate), "folder", "zone", "zone", str(folder), "--actor", "test")
    request = team / "wo/zone/request-one"
    request.parent.mkdir(parents=True)
    run(str(candidate), "folder", "request", "zone", "request-one", str(request),
        "--paths", "zone", "--actor", "test")
    (request / "zone/file.txt").write_text("changed\n")
    payload = {"transcript_path": str(transcript), "cwd": str(request), "stop_hook_active": False}
    result = subprocess.run([sys.executable, str(HOOK), "stop"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, timeout=5, check=False)
    assert result.returncode == 0
    assert not result.stdout.strip() or json.loads(result.stdout).get("decision") != "block"
    deadline = time.monotonic() + 15
    while not run("git", "for-each-ref", "--format=%(refname)", "refs/wuji/snap").stdout.strip():
        assert time.monotonic() < deadline, "no snapshot ref after 15 seconds"
        time.sleep(0.05)
