"""A cached fallback answers from the real same-tree job's record."""
import json
import os
import re
import select
import subprocess

from codeteam_ran import JOB_RAN


def test_submit_cached_waits_then_fallback_answers_from_record(cli_repo, root, tmp_path, unresponsive_runner):
    repo, env, _, _ = cli_repo
    queue = unresponsive_runner
    ready, release = tmp_path / "ready", tmp_path / "release"
    os.mkfifo(ready)
    os.mkfifo(release)
    command = ["sh", "-c", 'printf "ready\\n" > "$1"; read -r line < "$2"', "sh", str(ready), str(release)]
    submit = [str(root / "bin/zone-tool"), "job", "submit", "--class", "dev", "--wait", "30",
              "--key", "cached-wait-fallback"]
    ready_fd = os.open(ready, os.O_RDONLY | os.O_NONBLOCK)
    first = subprocess.Popen([*submit, "--", *command], cwd=repo, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    second = None
    try:
        assert select.select([ready_fd], [], [], 30)[0], "first job did not start its test"
        assert os.read(ready_fd, 100) == b"ready\n"
        first_jobs = set(queue.glob("*.json"))
        assert len(first_jobs) == 1
        second = subprocess.Popen([*submit, "--cached", "--", *command], cwd=repo, env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        waiting = second.stdout.readline()
        assert waiting.strip() == ("WAITING: the runner is not responding and a job is running in this worktree; "
                                   "waiting for it before running here")
        with release.open("w") as fifo:
            fifo.write("go\n")
        first_stdout, first_stderr = first.communicate(timeout=30)
        assert first.returncode == 0, first_stdout + first_stderr
        second_stdout, second_stderr = second.communicate(timeout=30)
    finally:
        os.close(ready_fd)
        for process in (first, second):
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()

    stdout = waiting + second_stdout
    assert second.returncode == 0, stdout + second_stderr
    jobs = set(queue.glob("*.json")) - first_jobs
    assert len(jobs) == 1
    job = json.loads(jobs.pop().read_text())
    assert job["state"] == "done"
    assert job.get("answered") is True
    assert job["result"] == "PASS"
    assert stdout.splitlines()[-1] == f"zone-test: PASS (exit 0); answered from record {job['record']}"
    assert not re.search(r"^zone-tool: queued \d+ s, ran \d+ s \(job .+\)$", stdout, re.MULTILINE)
    assert not JOB_RAN.findall(stdout)
