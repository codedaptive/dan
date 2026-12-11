import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pytest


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
    transcript = tmp_path / "transcript.jsonl"
    transcript.write_text('{}\n')
    return home, team, manifest, env, transcript


def _stop(env, transcript, cwd, active=False, mode="stop", payload=None):
    if payload is None:
        payload = {"transcript_path": str(transcript), "cwd": str(cwd), "stop_hook_active": active}
    return subprocess.run([sys.executable, str(HOOK), mode], input=json.dumps(payload),
                          text=True, capture_output=True, env=env, timeout=5, check=False)


def _wait(predicate, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return bool(predicate())


def _folder(tmp_path, team, scenario, kind, zone):
    folder = team / {"zone": "workcrews/zone/swt", "attempt": "attempts/try-1",
                     "other": "wo/other/request-two", "plain": "plain"}.get(
        scenario, "wo/zone/request-one")
    folder.mkdir(parents=True)
    if kind:
        gitdir = tmp_path / f"gitdir-{scenario}"
        gitdir.mkdir()
        (folder / ".git").write_text(f"gitdir: {gitdir}\n")
        (gitdir / "wuji-folder.json").write_text(json.dumps({"kind": kind, "zone": zone}))
    return folder


@pytest.mark.parametrize("mode,scenario,kind,zone,active,exit_code", [
    pytest.param("stop", "request", "request", "zone", False, 0, id="own-request"),
    pytest.param("stop", "subfolder", "request", "zone", False, 0, id="request-subfolder"),
    pytest.param("stop", "attempt", "attempt", "zone", False, 0, id="own-attempt"),
    pytest.param("stop", "active", "request", "zone", True, 0, id="stop-active"),
    pytest.param("stop", "failure", "request", "zone", False, 3, id="snapshot-fails"),
    pytest.param("stop", "absent-history", "request", "zone", False, 0, id="absent-history"),
    pytest.param("subagent-stop", "request", "request", "zone", False, 0, id="subagent-own-request"),
    pytest.param("subagent-stop", "attempt", "attempt", "zone", False, 0, id="subagent-own-attempt"),
    pytest.param("subagent-stop", "subfolder", "request", "zone", False, 0, id="subagent-request-subfolder"),
    pytest.param("subagent-stop", "earlier-elsewhere", "request", "zone", False, 0, id="subagent-last-cwd"),
])
def test_stop_ccwuji_snapshot(tmp_path, mode, scenario, kind, zone, active, exit_code):
    home, team, manifest, env, transcript = _environment(tmp_path)
    if scenario == "absent-history":
        manifest.write_text("[land]\n")
    folder = _folder(tmp_path, team, scenario, kind, zone)
    cwd = folder / "child" if scenario == "subfolder" else folder
    cwd.mkdir(exist_ok=True)
    record, release = tmp_path / "calls.jsonl", tmp_path / "release"
    fake = tmp_path / "ccwuji"
    fake.write_text(f"#!{sys.executable}\n" + '''import json, os, pathlib, sys, time
with open(os.environ["SNAP_RECORD"], "a") as f:
    f.write(json.dumps({"cwd": os.getcwd(), "argv": sys.argv[1:]}) + "\\n")
deadline = time.monotonic() + 10
while not pathlib.Path(os.environ["SNAP_RELEASE"]).exists() and time.monotonic() < deadline:
    time.sleep(0.05)
sys.exit(int(os.environ["SNAP_EXIT"]))
''')
    fake.chmod(0o755)
    env.update({"CODETEAM_CCWUJI": str(fake), "SNAP_RECORD": str(record),
                "SNAP_RELEASE": str(release), "SNAP_EXIT": str(exit_code)})
    payload = None
    if mode == "subagent-stop":
        agent_transcript = tmp_path / "agent.jsonl"
        (team / "workcrews/zone/swt").mkdir(parents=True)
        records = ([{"cwd": str(team / "elsewhere")}] if scenario == "earlier-elsewhere" else [])
        records.extend([{"cwd": str(cwd)}, {"type": "assistant"}])
        agent_transcript.write_text("".join(json.dumps(row) + "\n" for row in records))
        payload = {"cwd": str(team / "workcrews/zone/swt"), "agent_transcript_path": str(agent_transcript),
                   "transcript_path": str(transcript), "stop_hook_active": False,
                   "hook_event_name": "SubagentStop"}
    try:
        result = _stop(env, transcript, cwd, active, mode, payload)
    finally:
        release.touch()
    assert result.returncode == 0
    if mode == "subagent-stop":
        assert result.stdout == ""
    else:
        assert not result.stdout.strip() or json.loads(result.stdout).get("decision") != "block"
    assert _wait(lambda: record.exists() and record.stat().st_size > 0, 10)
    assert [json.loads(line) for line in record.read_text().splitlines()] == [
        {"cwd": str(folder), "argv": ["snapshot", "--actor", "codeteam-zone-guard"]}
    ]
    if exit_code:
        log = home / ".claude/audit/hook-events.log"
        assert _wait(lambda: log.exists() and "result=ccwuji_snapshot_failed" in log.read_text(), 10)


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
        agent_transcript = tmp_path / "agent.jsonl"
        if scenario != "missing-transcript":
            agent_transcript.write_text(json.dumps({"cwd": str(folder)} if folder else {"type": "assistant"}) + "\n")
        payload.update({"cwd": str(request), "agent_transcript_path": str(agent_transcript),
                        "hook_event_name": "SubagentStop"})
    calls = tmp_path / "calls.json"
    driver = '''import json, pathlib, runpy, subprocess, sys
hook, calls, mode = sys.argv[1:]
original_popen = subprocess.Popen
recorded = []
def popen(argv, *args, **kwargs):
    if isinstance(argv, (list, tuple)) and any(
        pathlib.Path(str(arg)).name == "ccwuji-snapshot-run.py" for arg in argv
    ):
        recorded.append([str(arg) for arg in argv])
        return None
    return original_popen(argv, *args, **kwargs)
subprocess.Popen = popen
sys.path.insert(0, str(pathlib.Path(hook).parent))
sys.argv = [hook, mode]
try:
    runpy.run_path(hook, run_name="__main__")
finally:
    pathlib.Path(calls).write_text(json.dumps(recorded))
'''
    result = subprocess.run([sys.executable, "-c", driver, str(HOOK), str(calls), mode], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, timeout=5, check=False)
    assert result.returncode == 0
    if mode == "subagent-stop":
        assert result.stdout == ""
    else:
        assert not result.stdout.strip() or json.loads(result.stdout).get("decision") != "block"
    assert json.loads(calls.read_text()) == []


def test_stop_ccwuji_snapshot_real(tmp_path):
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
        return subprocess.run(args, cwd=repo, env=env, text=True, capture_output=True, check=True)

    run("git", "init", "-b", "main")
    (repo / "zone").mkdir()
    (repo / "zone/file.txt").write_text("base\n")
    run("git", "add", ".")
    run("git", "commit", "-m", "base")
    run(str(candidate), "init", "--actor", "test", "--origin", "main", "--integration", "integration",
        "--remote", "origin", "--zone", "zone=zone", "--require-none", "--save-refuse-none")
    run(str(candidate), "folder", "zone", "zone", str(folder), "--actor", "test")
    request = team / "wo/zone/request-one"
    request.parent.mkdir(parents=True)
    run(str(candidate), "folder", "request", "zone", "request-one", str(request),
        "--paths", "zone", "--actor", "test")
    (request / "zone/file.txt").write_text("changed\n")
    result = _stop(env, transcript, request)
    assert result.returncode == 0
    assert not result.stdout.strip() or json.loads(result.stdout).get("decision") != "block"
    assert _wait(lambda: bool(run("git", "for-each-ref", "--format=%(refname)", "refs/wuji/snap").stdout.strip()), 15)
