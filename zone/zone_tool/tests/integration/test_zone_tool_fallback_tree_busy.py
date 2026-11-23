"""Fallback submits wait for a busy worktree and report locally run jobs."""
import fcntl
import json
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

import pytest

from codeteam_ran import JOB_RAN


@pytest.mark.parametrize("fresh,pid,ends,wait,exit_code,nested,fake_clock,beat_at,start_wait,tick,joined", [
    pytest.param(False, None, False, 3, 4, False, True, None, None, "0.2", False, id="hung-at-submit"),
    pytest.param(False, None, False, 4, 4, False, True, None, None, "0.75", False, id="busy-uneven-tick"),
    pytest.param(True, None, False, 4, 4, False, True, None, None, "0.2", False, id="stale-after-submit"),
    pytest.param(False, None, False, 4, 4, False, True, 2, None, "0.2", False, id="runner-beats-after-start"),
    pytest.param(False, None, False, 4, 4, False, True, None, "5", "0.2", False, id="start-wait-capped"),
    pytest.param(False, None, False, 4, 4, False, True, None, "5", "0.25", True, id="joined-restart-deadline"),
    pytest.param(False, None, False, 4, 4, False, True, None, "5", "0.75", True, id="joined-restart-uneven-tick"),
    pytest.param(False, None, True, 0, 0, False, True, None, None, "0.2", False, id="zero-wait-unlimited"),
    pytest.param(False, None, True, 30, 0, False, False, None, None, "0.2", False, id="busy-ends"),
    pytest.param(False, "dead", False, 3, 0, False, False, None, None, "0.2", False, id="dead-pid"),
    pytest.param(False, 0, False, 3, 0, False, False, None, None, "0.2", False, id="zero-pid"),
    pytest.param(False, -1, False, 3, 0, False, False, None, None, "0.2", False, id="negative-pid"),
    pytest.param(False, "123", False, 3, 0, False, False, None, None, "0.2", False, id="non-int-pid"),
    pytest.param(False, None, False, None, 0, False, False, None, None, "0.2", False, id="no-wait"),
    pytest.param(False, None, False, 3, 0, True, False, None, None, "0.2", False, id="nested"),
])
def test_submit_fallback_waits_for_tree(cli_repo, root, tmp_path, fake_clock_cli, fresh, pid, ends, wait, exit_code,
                                        nested, fake_clock, beat_at, start_wait, tick, joined):
    repo, env, _, git = cli_repo
    queue = Path(env["CODETEAM_QUEUE_DIR"])
    queue.mkdir()
    env.update(CODETEAM_BUILDQ_TICK=tick, CODETEAM_BUILDQ_START_WAIT="0.5", CODETEAM_BUILDQ_STALE="1",
               CODETEAM_BUILDQ_LAUNCH="/usr/bin/true", PYTHONUNBUFFERED="1", ZONE_CHECK="0")
    if beat_at is not None:
        env.update(CODETEAM_BUILDQ_START_WAIT="5", CODETEAM_BUILDQ_STALE="100")
    env["CODETEAM_BUILDQ_START_WAIT"] = start_wait or env["CODETEAM_BUILDQ_START_WAIT"]
    if pid == "dead":
        child = subprocess.Popen(["/usr/bin/true"])
        pid = child.pid
        child.wait()
    busy = {"ticket": "busy", "kind": "run", "class": "dev", "state": "running", "submitted": time.time(),
            "key": "lane zonetool", "command": ["true"], "worktree": git("rev-parse", "--show-toplevel"),
            "test_flags": [], "record": str(tmp_path / "busy-record"), "pid": pid}
    busy_file = queue / "busy.json"
    if not nested and beat_at is None and not joined:
        busy_file.write_text(json.dumps(busy))
    marker = tmp_path / "ran"
    tool = str(root / "bin/zone-tool")
    command = ["/usr/bin/touch", str(marker)]
    if joined:
        busy.update(state="queued", key="", command=command)
        busy_file.write_text(json.dumps(busy))
    if nested:
        command = ["sh", "-c", shlex.join([tool, "job", "submit", "--class", "dev", "--wait", "3", "--", *command])]
    args = [tool, "job", "submit", "--class", "dev"]
    if wait is not None:
        args += ["--wait", str(wait)]
    if joined:
        args += ["--single"]
    waiting = "WAITING: the runner is not responding and a job is running in this worktree; waiting for it before running here"
    with (queue / ".runner.lock").open("w") as lock:
        if not joined:
            fcntl.flock(lock, fcntl.LOCK_EX)
        beat = queue.parent / "queue-runner.json"
        if beat_at is None:
            beat.write_text(json.dumps({"beat": time.time() - (0 if fresh else 100)}))
        elapsed = tmp_path / "elapsed"
        if fake_clock:
            args = [sys.executable, str(fake_clock_cli), tool, str(beat), str(elapsed), str(busy_file),
                    "0" if fresh else "100", "120" if wait == 0 else "", str(beat_at or ""), *args[1:]]
        with subprocess.Popen([*args, "--", *command], cwd=repo, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
            lines = []
            for line in process.stdout:
                lines.append(line)
                if ends and wait != 0 and line.rstrip("\n") == waiting:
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
        assert stdout.splitlines().count(waiting) == (0 if beat_at is not None or joined else 1), stdout + stderr
        if ends:
            assert marker.exists()
        else:
            assert "WAITING: zone-tool job wait " in stdout
            assert not marker.exists()
            submitted = [json.loads(p.read_text()) for p in queue.glob("*.json") if p.name != "busy.json"]
            if joined:
                assert not submitted
                submitted = [json.loads(busy_file.read_text())]
            assert len(submitted) == 1
            assert submitted[0]["state"] == "queued"
            assert f"WAITING: zone-tool job wait {submitted[0]['ticket']}" in stdout.splitlines()
    if fake_clock:
        if wait == 0:
            assert float(elapsed.read_text()) > 100
        else:
            assert wait <= float(elapsed.read_text()) <= wait + 0.21


def test_submit_fallback_logs_and_reports_run(cli_repo):
    _, env, tool, _ = cli_repo
    queue = Path(env["CODETEAM_QUEUE_DIR"])
    queue.mkdir()
    env.update(CODETEAM_BUILDQ_STALE="1", CODETEAM_BUILDQ_TICK="0.2", CODETEAM_BUILDQ_START_WAIT="0.5",
               CODETEAM_BUILDQ_LAUNCH="/usr/bin/true", ZONE_CHECK="0")
    (queue.parent / "queue-runner.json").write_text(json.dumps({"beat": time.time() - 100}))
    with (queue / ".runner.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = tool("job", "submit", "--class", "dev", "--wait", "10", "--",
                      "sh", "-c", "echo fallback-run-marker-7382; sleep 2")

    assert result.returncode == 0, result.stdout + result.stderr
    jobs = list(queue.glob("*.json"))
    assert len(jobs) == 1
    ticket = json.loads(jobs[0].read_text())["ticket"]
    log = queue / f"{ticket}.log"
    assert log.is_file(), f"missing job log {log}"
    assert "fallback-run-marker-7382" in log.read_text()
    lines = result.stdout.splitlines()
    assert lines.count("fallback-run-marker-7382") == 1
    marker_index = lines.index("fallback-run-marker-7382")
    ran_lines = [i for i, line in enumerate(lines) if re.fullmatch(
        rf"zone-tool: queued \d+ s, ran \d+ s \(job {re.escape(ticket)}(?:, build \d+ s)?\)", line)]
    assert len(ran_lines) == 1, result.stdout
    assert marker_index < ran_lines[0]
    timings = re.fullmatch(
        rf"zone-tool: queued (\d+) s, ran (\d+) s \(job {re.escape(ticket)}(?:, build \d+ s)?\)",
        lines[ran_lines[0]],
    )
    job = json.loads(jobs[0].read_text())
    assert timings.groups() == (f"{job['started'] - job['submitted']:.0f}",
                                f"{job['finished'] - job['started']:.0f}")
    assert int(timings.group(2)) >= 2
    assert re.fullmatch(r"zone-test: PASS \(exit 0\); record .+", lines[ran_lines[0] + 1])
    assert len(JOB_RAN.findall(result.stdout)) == 1
