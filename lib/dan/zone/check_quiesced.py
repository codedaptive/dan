"""Whether work in a checkout has finished."""
from dan.zone.read_jobs import read_jobs


def check_quiesced(root, ports) -> str | None:
    """Why the checkout is still in use, or None with a clean tree and no queued or running job."""
    if ports.git.status(str(root), untracked="normal"):
        return f"{root} is not quiesced (uncommitted changes); nothing removed"
    for job in read_jobs(ports.queue, ports=ports):
        if job["worktree"] == str(root) and job["state"] in ("queued", "running"):
            return f"{root} is not quiesced (active job {job['ticket']}); nothing removed"
    return None
