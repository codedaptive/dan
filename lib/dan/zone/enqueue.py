"""Write the job to the queue, or with single answer with an identical queued or running job."""
from dan.zone.flag_value import flag_value
from dan.zone.read_job import read_job
from dan.zone.read_jobs import read_jobs


def _identical(j, job):
    return (j["kind"] == "run" and j["state"] in ("queued", "running") and j["worktree"] == job["worktree"]
            and j["key"] == job["key"] and j["command"] == job["command"]
            and flag_value(j["test_flags"], "--salt") == flag_value(job["test_flags"], "--salt"))


def enqueue(q, job, single, *, ports):
    """Write the job and return (ticket, True); with single, an identical job (worktree, key, salt and command)
    still queued or running answers instead: (its ticket, False). The queue is scanned outside Q/.lock and only the
    matches are re-read under it, so two identical submits that race may both write (a duplicate run, which
    tree_busy serializes and --single answers from a matching record)."""
    ports.files.ensure_folder(q, private=True)
    matches = [j["ticket"] for j in read_jobs(q, ports=ports) if _identical(j, job)] if single else []
    with ports.rules.queue_lock(ports, q):
        for ticket in matches:
            j = read_job(q, ticket, ports=ports)
            if j and _identical(j, job):
                return ticket, False
        ports.rules.store_job(ports, q, job["ticket"], job)
    return job["ticket"], True
