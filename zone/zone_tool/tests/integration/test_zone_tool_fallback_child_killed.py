"""A fallback child killed before settling records its killing signal."""
import contextlib
import json
import os
import signal
import subprocess


def test_fallback_child_killed_records_signal(cli_repo, root, unresponsive_runner):
    repo, env, _, _ = cli_repo
    queue = unresponsive_runner
    process = subprocess.Popen(
        [str(root / "bin/zone-tool"), "job", "submit", "--class", "dev", "--wait", "0", "--",
         "sh", "-c", 'kill -KILL "$PPID"'],
        cwd=repo, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
    )
    try:
        process.wait()
        jobs = list(queue.glob("*.json"))
        assert len(jobs) == 1
        job = json.loads(jobs[0].read_text())
        assert job["ticket"]
        assert job["fallback"] is True
        assert job["state"] == "done"
        assert job["exit"] == -9
        assert job.get("exit_reason") == "killed by SIGKILL"
    finally:
        groups = {process.pid}
        for path in queue.glob("*.json"):
            job = json.loads(path.read_text())
            if job.get("fallback") and job.get("pid"):
                groups.add(job["pid"])
        for group in groups:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(group, signal.SIGKILL)
        process.wait()
