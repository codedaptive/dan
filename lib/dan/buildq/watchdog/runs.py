from dan.buildq.ps_command import ps_command
from dan.buildq.slot.ps_guard import PsGuard
from dan.model.job_alive import job_alive


def runs(ports, job):
    """The job's process is alive by dan.model.job_alive and is still its tool."""
    if not job_alive(job, ports.proc.pid_alive) or not job.get("tool"):
        return False
    return job["tool"] in ps_command(PsGuard.for_watchdog(ports), int(job["pid"]), missing="")
