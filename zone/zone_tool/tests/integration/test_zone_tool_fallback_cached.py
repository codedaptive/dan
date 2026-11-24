"""A cached fallback answers from the real same-tree job's record."""
import json
import re

from codeteam_ran import JOB_RAN


def test_submit_cached_waits_then_fallback_answers_from_record(unresponsive_runner, held_same_tree_job):
    queue = unresponsive_runner
    held = held_same_tree_job
    first = held.submit()
    held.wait_ready()
    first_jobs = set(queue.glob("*.json"))
    assert len(first_jobs) == 1
    second = held.submit("--cached")
    waiting = second.stdout.readline()
    assert waiting.strip() == ("WAITING: the runner is not responding and a job is running in this worktree; "
                               "waiting for it before running here")
    held.release()
    first_stdout, first_stderr = first.communicate(timeout=30)
    assert first.returncode == 0, first_stdout + first_stderr
    second_stdout, second_stderr = second.communicate(timeout=30)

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
