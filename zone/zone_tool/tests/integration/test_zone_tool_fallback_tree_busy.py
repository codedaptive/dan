"""Fallback submits wait for a live job in the same worktree."""
import fcntl
import json
import shlex
import subprocess
import time
from pathlib import Path

import pytest


@pytest.mark.parametrize("fresh,pid,ends,wait,exit_code,nested", [
    pytest.param(False, None, False, 3, 4, False, id="hung-at-submit"),
    pytest.param(True, None, False, 4, 4, False, id="stale-after-submit"),
    pytest.param(False, None, True, 3, 0, False, id="busy-ends"),
    pytest.param(False, "dead", False, 3, 0, False, id="dead-pid"),
    pytest.param(False, 0, False, 3, 0, False, id="zero-pid"),
    pytest.param(False, -1, False, 3, 0, False, id="negative-pid"),
    pytest.param(False, "123", False, 3, 0, False, id="non-int-pid"),
    pytest.param(False, None, False, None, 0, False, id="no-wait"),
    pytest.param(False, None, False, 3, 0, True, id="nested"),
])
def test_submit_fallback_waits_for_tree(cli_repo, root, tmp_path, fresh, pid, ends, wait, exit_code, nested):
    repo, env, _, git = cli_repo
    queue = Path(env["CODETEAM_QUEUE_DIR"])
    queue.mkdir()
    env.update(CODETEAM_BUILDQ_TICK="0.2", CODETEAM_BUILDQ_START_WAIT="0.5", CODETEAM_BUILDQ_STALE="1",
               CODETEAM_BUILDQ_LAUNCH="/usr/bin/true", PYTHONUNBUFFERED="1", ZONE_CHECK="0")
    if pid == "dead":
        child = subprocess.Popen(["/usr/bin/true"])
        pid = child.pid
        child.wait()
    busy = {"ticket": "busy", "kind": "run", "class": "dev", "state": "running", "submitted": time.time(),
            "key": "lane zonetool", "command": ["true"], "worktree": git("rev-parse", "--show-toplevel"),
            "test_flags": [], "record": str(tmp_path / "busy-record"), "pid": pid}
    busy_file = queue / "busy.json"
    if not nested:
        busy_file.write_text(json.dumps(busy))
    marker = tmp_path / "ran"
    tool = str(root / "bin/zone-tool")
    command = ["/usr/bin/touch", str(marker)]
    if nested:
        command = ["sh", "-c", shlex.join([tool, "job", "submit", "--class", "dev", "--wait", "3", "--", *command])]
    args = [tool, "job", "submit", "--class", "dev"]
    if wait is not None:
        args += ["--wait", str(wait)]
    waiting = "WAITING: the runner is not responding and a job is running in this worktree; waiting for it before running here"
    with (queue / ".runner.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        (queue.parent / "queue-runner.json").write_text(json.dumps({"beat": time.time() - (0 if fresh else 100)}))
        with subprocess.Popen([*args, "--", *command], cwd=repo, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
            lines = []
            for line in process.stdout:
                lines.append(line)
                if ends and line.rstrip("\n") == waiting:
                    busy["state"] = "done"
                    replacement = queue / ".busy-replacement"
                    replacement.write_text(json.dumps(busy))
                    replacement.replace(busy_file)
            _, stderr = process.communicate(timeout=15)
        stdout = "".join(lines)
    assert process.returncode == exit_code, stdout + stderr
    if nested:
        assert marker.exists()
    elif pid is not None:
        assert waiting not in stdout
        assert marker.exists()
        submitted = [json.loads(p.read_text()) for p in queue.glob("*.json") if p.name != "busy.json"]
        assert len(submitted) == 1
        assert submitted[0].get("fallback") is True
    elif wait is None:
        queued = "QUEUED: the runner is not responding and a job is running in this worktree; the job stays queued for the runner"
        assert stdout.splitlines().count(queued) == 1, stdout + stderr
        assert waiting not in stdout
        assert not marker.exists()
        submitted = [json.loads(p.read_text()) for p in queue.glob("*.json") if p.name != "busy.json"]
        assert len(submitted) == 1
        assert submitted[0]["state"] == "queued"
        assert stdout.splitlines()[-1] == submitted[0]["ticket"]
    else:
        assert stdout.splitlines().count(waiting) == 1, stdout + stderr
        if ends:
            assert marker.exists()
        else:
            assert "WAITING: zone-tool job wait " in stdout
            assert not marker.exists()
            submitted = [json.loads(p.read_text()) for p in queue.glob("*.json") if p.name != "busy.json"]
            assert len(submitted) == 1
            assert submitted[0]["state"] == "queued"
