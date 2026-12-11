"""Write a job file atomically (temp file, then rename), 0600."""
import json
import os

import codeteam_settled_env


def write_job(q, job):
    """Atomic (temp file, then rename), 0600: the job holds the submitter's whole environment while it is queued or
    running, and its env is emptied when it settles (D560)."""
    tmp = q / f".{job['ticket']}.json.tmp"
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(codeteam_settled_env.settled_env(job), f)
    os.replace(tmp, q / f"{job['ticket']}.json")
