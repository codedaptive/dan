"""Whether a job's process is gone."""
from dan.model.pid_started import pid_started


def job_process_gone(job, *, ports) -> bool:
    """False for a null pid: buildq writes one between marking the job running and spawning its process, so the job is
    live, as claim_fallback counts it."""
    pid = job.get("pid")
    if pid is None:
        return False
    return not ports.proc.pid_alive(pid, started=pid_started(job))
