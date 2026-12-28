from dan.jin.argv import proof_level
from dan.zone.flag_value import flag_value
from dan.zone.is_listing_run import is_listing_run
from dan.zone.read_job import read_job
from dan.zone.read_jobs import read_jobs


def _live(j, job):
    return j["kind"] == "run" and j["state"] in ("queued", "running") and j["worktree"] == job["worktree"]


def _identical(j, job):
    return (_live(j, job) and j["key"] == job["key"] and j["command"] == job["command"]
            and is_listing_run(j.get("env") or {}) == is_listing_run(job.get("env") or {})
            and flag_value(j["test_flags"], "--salt") == flag_value(job["test_flags"], "--salt"))


def _same_prove(j, job):
    return (_live(j, job) and j.get("stopped") is None and j.get("class") == job.get("class")
            and proof_level(j["worktree"], j.get("env") or {}) == proof_level(job["worktree"], job.get("env") or {}))


def enqueue(q, job, single, *, ports, prove=False):
    match = _same_prove if prove else _identical if single else None
    ports.files.ensure_folder(q, private=True)
    matches = [j["ticket"] for j in read_jobs(q, ports=ports) if match(j, job)] if match else []
    with ports.rules.queue_lock(ports, q, job["ticket"]):
        for ticket in matches:
            j = read_job(q, ticket, ports=ports)
            if j and match(j, job):
                return ticket, False
        ports.rules.store_job(ports, q, job["ticket"], job)
    return job["ticket"], True
