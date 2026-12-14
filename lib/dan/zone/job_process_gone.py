"""Whether a job's process is gone."""


def job_process_gone(job, *, ports) -> bool:
    """False for a null pid: buildq writes one between marking the job running and spawning its process, so the job is
    live, as claim_fallback counts it. Otherwise True when the pid is not a positive int, names no live process, or
    names a zombie: a zombie still answers kill-0, so pid_alive counts it live, and ps shows its stat starting with
    Z."""
    pid = job.get("pid")
    if pid is None:
        return False
    return not ports.proc.pid_alive(pid)
