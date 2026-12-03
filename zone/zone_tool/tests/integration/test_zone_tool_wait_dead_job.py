"""A waiting CLI returns when a running job dies or its runner cannot start."""
import contextlib
import fcntl
import json
import subprocess
import time
from pathlib import Path

import pytest


TICKET = "20261202-120000-abcdef"


def _queue(cli_repo):
    repo, env, _, _ = cli_repo
    queue = Path(env["CODETEAM_QUEUE_DIR"])
    queue.mkdir()
    env.update(CODETEAM_BUILDQ_TICK="0.2", CODETEAM_BUILDQ_STALE="1", CODETEAM_BUILDQ_GONE_GRACE="1",
               CODETEAM_BUILDQ_START_WAIT="0.5", CODETEAM_BUILDQ_LAUNCH="/usr/bin/true", ZONE_CHECK="0")
    return repo, env, queue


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
def test_waiting_cli_reports_dead_job(cli_repo, root, tmp_path, verb, death, runner, max_wait, grace, record_case):
    repo, env, queue = _queue(cli_repo)
    env["CODETEAM_BUILDQ_GONE_GRACE"] = str(grace)
    if runner != "absent":
        (queue.parent / "queue-runner.json").write_text(json.dumps({"beat": time.time() + (3600 if runner == "beating" else -100)}))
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
            process = subprocess.Popen([str(root / "bin/zone-tool"), "job", *args], cwd=repo, env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if verb == "submit":
                until = time.monotonic() + 20
                while time.monotonic() < until:
                    jobs = list(queue.glob("*.json"))
                    if jobs and json.loads(jobs[0].read_text())["state"] == "queued":
                        break
                    assert process.poll() is None, "submit exited before queueing the job"
                    time.sleep(0.05)
                else:
                    pytest.fail("submit did not queue a job")
                assert len(jobs) == 1
                job_path = jobs[0]
                job = json.loads(job_path.read_text())
                job.update(state="running", pid=child.pid, started=time.time())
                job_path.write_text(json.dumps(job))
                before = job_path.read_bytes()
            elif child:
                time.sleep(0.5)
                assert process.poll() is None, "wait exited before the job was killed"
            if child:
                child.kill()
                killed = True
                if death == "killed":
                    child.wait()
            try:
                stdout, stderr = process.communicate(timeout=60)
            except subprocess.TimeoutExpired:
                pytest.fail("zone-tool did not return within 60 seconds")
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


def test_wait_reports_runner_could_not_start(cli_repo, root):
    repo, env, queue = _queue(cli_repo)
    (queue / f"{TICKET}.json").write_text(json.dumps(_job(repo, "queued")))
    process = subprocess.Popen([str(root / "bin/zone-tool"), "job", "wait", TICKET, "--max", "0"],
                               cwd=repo, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        try:
            stdout, stderr = process.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            pytest.fail("zone-tool did not return within 60 seconds when the runner could not start")
        assert process.returncode == 4, (stdout, stderr)
        lines = stdout.splitlines()
        assert any(line.startswith("WAITING: the runner could not start: ") for line in lines), stdout
        assert lines[-1] == f"WAITING: zone-tool job wait {TICKET}"
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
