"""One job file of the queue, or None when it is unreadable or not one of ours."""
import json

# What a reader needs of a job file: a file in Q that lacks any of these is not one of ours, and is skipped.
JOB_KEYS = {"ticket", "kind", "class", "state", "submitted", "key", "command", "worktree", "test_flags", "record"}


def read_job(q, ticket, *, ports):
    try:
        job = json.loads(ports.files.read_text(q / f"{ticket}.json"))
    except (OSError, ValueError):
        return None
    return job if isinstance(job, dict) and JOB_KEYS <= job.keys() else None
