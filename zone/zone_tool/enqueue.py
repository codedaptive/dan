"""Write the job to the queue, or with single answer with an identical queued or running job."""
from zone_tool.flag_value import flag_value
from zone_tool.queue_lock import queue_lock
from zone_tool.read_job import read_job
from zone_tool.read_jobs import read_jobs
from zone_tool.write_job import write_job


def _identical(j, job):
    return (j["kind"] == "run" and j["state"] in ("queued", "running") and j["worktree"] == job["worktree"]
            and j["key"] == job["key"] and j["command"] == job["command"]
            and flag_value(j["test_flags"], "--salt") == flag_value(job["test_flags"], "--salt"))


def enqueue(q, job, single):
    """Write the job and return (ticket, True); with single, an identical job (worktree, key, salt and command)
    still queued or running answers instead: (its ticket, False). The queue is scanned outside Q/.lock and only the
    matches are re-read under it, so two identical submits that race may both write (a duplicate run, which
    tree_busy serializes and --single answers from a matching record)."""
    q.mkdir(mode=0o700, parents=True, exist_ok=True)
    matches = [j["ticket"] for j in read_jobs(q) if _identical(j, job)] if single else []
    with queue_lock(q):
        for ticket in matches:
            j = read_job(q, ticket)
            if j and _identical(j, job):
                return ticket, False
        write_job(q, job)
    return job["ticket"], True
