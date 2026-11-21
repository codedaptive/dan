"""Write the job to the queue, or with single answer with an identical queued or running job."""
from zone_tool.flag_value import flag_value
from zone_tool.queue_lock import queue_lock
from zone_tool.read_jobs import read_jobs
from zone_tool.write_job import write_job


def enqueue(q, job, single):
    """Write the job and return (ticket, True); with single, an identical job (worktree, key, salt and command)
    still queued or running answers instead: (its ticket, False)."""
    q.mkdir(mode=0o700, parents=True, exist_ok=True)
    with queue_lock(q):
        if single:
            for j in read_jobs(q):
                if (j["kind"] == "run" and j["state"] in ("queued", "running") and j["worktree"] == job["worktree"]
                        and j["key"] == job["key"] and j["command"] == job["command"]
                        and flag_value(j["test_flags"], "--salt") == flag_value(job["test_flags"], "--salt")):
                    return j["ticket"], False
        write_job(q, job)
    return job["ticket"], True
