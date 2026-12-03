"""Whether a job's process is gone."""
import subprocess

from codeteam_pid_alive import pid_alive


def job_process_gone(job) -> bool:
    """False for a null pid: buildq writes one between marking the job running and spawning its process, so the job is
    live, as claim_fallback counts it. Otherwise True when the pid is not a positive int, names no live process, or
    names a zombie: a zombie still answers kill-0, so pid_alive counts it live, and ps shows its stat starting with
    Z."""
    pid = job.get("pid")
    if pid is None:
        return False
    if not pid_alive(pid):
        return True
    r = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)
    return r.returncode != 0 or r.stdout.strip().startswith("Z")
