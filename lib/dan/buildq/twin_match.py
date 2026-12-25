from dan.buildq.shared_running import SHARED_RUNNING


def twin_match(job: dict, other: dict) -> bool:
    if (other.get("worktree"), other.get("cwd"), other.get("command")) != (
            job.get("worktree"), job.get("cwd"), job.get("command")):
        return False
    if job.get("tool") not in SHARED_RUNNING:
        return True
    return job.get("fingerprint") is not None and other.get("fingerprint") == job.get("fingerprint")
