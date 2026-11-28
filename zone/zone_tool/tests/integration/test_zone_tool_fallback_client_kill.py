"""A fallback job survives the loss of its submitting client."""
import contextlib
import json
import os
import signal
import subprocess
import time
from pathlib import Path


def test_integration_fallback_job_survives_client_process_group_sigterm(cli_repo, root, tmp_path, unresponsive_runner):
    repo, env, _, _ = cli_repo
    queue = unresponsive_runner
    child_pid = tmp_path / "command.pid"
    command = 'echo "$$" > "$1"; echo started; sleep 3; echo finished-output'
    process = subprocess.Popen(
        [str(root / "bin/zone-tool"), "job", "submit", "--class", "dev", "--wait", "0", "--",
         "sh", "-c", command, "sh", str(child_pid)],
        cwd=repo, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
    )
    groups = {process.pid}
    try:
        job = {}
        # No deadline: the poll ends when the job runs its command in the fallback child (the job's pid is the
        # child's, no longer the client's), or when the client has ended, which the assert below then reports.
        while process.poll() is None:
            jobs = list(queue.glob("*.json"))
            if jobs:
                job = json.loads(jobs[0].read_text())
                if (job.get("state") == "running" and job.get("fallback") is True and job.get("pid") != process.pid
                        and child_pid.exists() and child_pid.read_text().strip()):
                    break
            time.sleep(0.05)
        assert (job.get("state") == "running" and job.get("fallback") is True
                and child_pid.exists() and child_pid.read_text().strip()), job
        for pid in (process.pid, job.get("pid"), int(child_pid.read_text())):
            if pid:
                with contextlib.suppress(ProcessLookupError):
                    group = os.getpgid(pid)
                    if group != os.getpgrp():
                        groups.add(group)
        os.killpg(process.pid, signal.SIGTERM)
        assert process.wait() == -signal.SIGTERM

        # The detached child is not this test's child (launchd reaps it), so its end shows as its pid gone.
        detached = json.loads(jobs[0].read_text())["pid"]
        with contextlib.suppress(ProcessLookupError):
            while True:
                os.kill(detached, 0)
                time.sleep(0.05)
        job = json.loads(jobs[0].read_text())
        assert job["state"] == "done"
        record = Path(job["record"])
        assert record.is_file()
        assert job["record_mtime"] is None or record.stat().st_mtime > job["record_mtime"]
        assert json.loads(record.read_text())["result"] == "PASS"
        assert "finished-output" in (queue / f"{job['ticket']}.log").read_text()
    finally:
        pid_text = child_pid.read_text().strip() if child_pid.exists() else ""
        for pid in (job.get("pid"), int(pid_text) if pid_text.isdigit() else None):
            if pid:
                with contextlib.suppress(ProcessLookupError):
                    group = os.getpgid(pid)
                    if group != os.getpgrp():
                        groups.add(group)
        for group in groups:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(group, signal.SIGKILL)
        process.wait()
