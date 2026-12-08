"""A waiting CLI returns when a running job dies or its runner cannot start.

zone-tool runs under fake_clock_cli: its sleeps return at once and advance its own clock, so the tick, the gone grace
and the runner's start wait cost no real time. The child's death stays a real process event. zone-tool polls flat
out while the child lives, so the tick is small: the 600 s limit is 12000 polls away and the beating runner's hour
72000, far more than it makes before the test kills the child, so no row crosses a threshold it depends on first."""
import contextlib
import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest


TICKET = "20261202-120000-abcdef"


def _queue(cli_repo):
    repo, env, _, _ = cli_repo
    queue = Path(env["CODETEAM_QUEUE_DIR"])
    queue.mkdir()
    env.update(CODETEAM_BUILDQ_TICK="0.05", CODETEAM_BUILDQ_STALE="1", CODETEAM_BUILDQ_GONE_GRACE="1",
               CODETEAM_BUILDQ_START_WAIT="0.5", CODETEAM_BUILDQ_LAUNCH="/usr/bin/true", ZONE_CHECK="0")
    return repo, env, queue


def _zone_tool(root, shim, tmp_path, beat, offset, release_at, args):
    """zone-tool's job verb under the fake clock (fake_clock_cli). At start the shim writes beat as {"beat": start -
    offset}; with release_at set, at its first sleep from release_at fake seconds it marks tmp_path/slept.json done,
    the test's sign that zone-tool is polling."""
    (tmp_path / "slept.json").write_text(json.dumps({"state": "running"}))
    return [sys.executable, str(shim), str(root / "bin/zone-tool"), str(beat), str(tmp_path / "elapsed"),
            str(tmp_path / "slept.json"), offset, release_at, "", "job", *args]


def _job(repo, state, pid=None):
    return {"ticket": TICKET, "kind": "run", "class": "dev", "state": state, "submitted": time.time(),
            "key": "dead-job", "command": ["sleep", "600"], "worktree": str(repo), "test_flags": [],
            "record": None, "started": time.time() if state == "running" else None, "pid": pid}


@pytest.mark.parametrize("verb,death,runner,max_wait,grace,record_case", [
    ("wait", "killed", "beating", 0, 1, "none"),
    ("wait", "zombie", "beating", 0, 1, "none"),
    ("wait", "killed", "hung", 0, 600, "none"),
    ("submit", "killed", "beating", 0, 1, "none"),
    ("wait", "killed", "beating", 600, 1, "none"),
    ("wait", "null", "beating", 3, 1, "none"),
    ("wait", "null", "hung", 0, 600, "none"),
    ("wait", "null", "absent", 0, 1, "none"),
    ("wait", "killed", "beating", 0, 1, "fresh"),
    ("wait", "killed", "beating", 0, 1, "stale"),
    ("wait", "killed", "beating", 0, 1, "stopped"),
    ("wait", "killed", "beating", 0, 1, "ccjin"),
])
def test_waiting_cli_reports_dead_job(cli_repo, root, tmp_path, fake_clock_cli, verb, death, runner, max_wait, grace,
                                      record_case):
    repo, env, queue = _queue(cli_repo)
    env["CODETEAM_BUILDQ_GONE_GRACE"] = str(grace)
    # A beating runner's beat is an hour ahead, a hung one's 100 s behind; an absent runner has no beat file (the
    # shim's beat goes to a file nothing reads).
    beat = queue.parent / "queue-runner.json" if runner != "absent" else tmp_path / "unread-beat.json"
    offset = {"beating": "-3600", "hung": "100", "absent": "0"}[runner]
    with ((queue / ".runner.lock").open("w") if runner != "absent" else contextlib.nullcontext()) as lock:
        if lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
        child = subprocess.Popen(["sleep", "600"]) if death != "null" else None
        process = None
        killed = False
        try:
            if verb == "wait":
                job_path = queue / f"{TICKET}.json"
                job = _job(repo, "running", child.pid if child else None)
                if record_case != "none":
                    record = tmp_path / "record.json"
                    record.write_text(json.dumps({"result": "PASS", "exit": 0}))
                    job.update(record=str(record), record_mtime=time.time() + (1000 if record_case == "stale" else -1000))
                    if record_case == "stopped":
                        job.update(stopped=time.time(), reason="hung: no output for 900 s, 0.0 CPU s (threshold 900 s)")
                    if record_case == "ccjin":
                        manifest = tmp_path / "team.toml"
                        manifest.write_text('[land]\nroot_files = ["jin.toml"]\n')
                        job["env"] = {"CODETEAM_MANIFEST": str(manifest)}
                job_path.write_text(json.dumps(job))
                before = job_path.read_bytes()
                args = ["wait", TICKET, "--max", str(max_wait)]
            else:
                args = ["submit", "--class", "dev", "--wait", "0", "--", "sh", "-c", "sleep 600"]
            process = subprocess.Popen(_zone_tool(root, fake_clock_cli, tmp_path, beat, offset, "0" if child else "",
                                                  args),
                                       cwd=repo, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if verb == "submit":
                while not (jobs := list(queue.glob("*.json"))) or json.loads(jobs[0].read_text())["state"] != "queued":
                    assert process.poll() is None, "submit exited before queueing the job"
                    time.sleep(0.05)
                assert len(jobs) == 1
                job_path = jobs[0]
                job = json.loads(job_path.read_text())
                job.update(state="running", pid=child.pid, started=time.time())
                # Replaced whole, so zone-tool, reading the job on every poll, never reads it half written.
                running = queue / ".running.tmp"
                running.write_text(json.dumps(job))
                os.replace(running, job_path)
                before = job_path.read_bytes()
            elif child:
                while "done" not in (tmp_path / "slept.json").read_text():
                    assert process.poll() is None, "wait exited before the job was killed"
                    time.sleep(0.01)
                assert process.poll() is None, "wait exited before the job was killed"
            if child:
                child.kill()
                killed = True
                if death == "killed":
                    child.wait()
            stdout, stderr = process.communicate()
            lines = stdout.splitlines()
            assert job_path.read_bytes() == before
            if death == "null" and runner == "beating":
                assert process.returncode == 4, (stdout, stderr)
                assert lines[-1] == f"WAITING: zone-tool job wait {TICKET}"
                assert not any(line.startswith("BROKEN:") for line in lines), stdout
            elif record_case == "fresh":
                assert process.returncode == 0, (stdout, stderr)
                assert any(line.startswith("zone-test: PASS (exit 0)") for line in lines), stdout
            else:
                assert process.returncode == 3, (stdout, stderr)
                if death == "null":
                    reason = "the runner stopped before it started this job"
                elif record_case == "stopped":
                    reason = "hung: no output for 900 s, 0.0 CPU s (threshold 900 s)"
                elif record_case == "ccjin":
                    reason = ("ccjin gave no pass or fail verdict (an exit other than 0 or 1, zone-tool's no-check "
                              "code among them, a kill by signal, or a job the runner adopted after a restart)")
                else:
                    reason = "process gone without a fresh record"
                adopted = "the runner adopted the job after a restart and could not collect its exit"
                assert lines.count(f"BROKEN: {reason} (exit unknown, {adopted})") == 1, stdout
        finally:
            if process is not None and process.poll() is None:
                process.kill()
            if process is not None:
                process.wait()
            if child:
                if not killed:
                    child.kill()
                child.wait()


def test_wait_reports_runner_could_not_start(cli_repo, root, tmp_path, fake_clock_cli):
    repo, env, queue = _queue(cli_repo)
    (queue / f"{TICKET}.json").write_text(json.dumps(_job(repo, "queued")))
    # No runner: no lock, no beat file (the shim's beat goes to a file nothing reads).
    process = subprocess.Popen(_zone_tool(root, fake_clock_cli, tmp_path, tmp_path / "unread-beat.json", "0", "",
                                          ["wait", TICKET, "--max", "0"]),
                               cwd=repo, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        stdout, stderr = process.communicate()
        assert process.returncode == 4, (stdout, stderr)
        lines = stdout.splitlines()
        assert any(line.startswith("WAITING: the runner could not start: ") for line in lines), stdout
        assert lines[-1] == f"WAITING: zone-tool job wait {TICKET}"
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
