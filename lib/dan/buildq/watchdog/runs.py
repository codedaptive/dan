from dan.buildq.pid_started import pid_started
from dan.buildq.ps_command import ps_command


def runs(ports, job):
    """The job's process is alive and is still its tool (the build queue runner's own check,
    dan.buildq.runner.runner_reconcile): a job file outlives its process, and the pid may since belong to something
    else (Kong, queue-sweeper F-1); a process that started after the job's pid_started is that something else."""
    if not ports.proc.pid_alive(job.get("pid"), started=pid_started(job)) or not job.get("tool"):
        return False
    return job["tool"] in ps_command(ports.proc, int(job["pid"]))
