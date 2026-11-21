import subprocess

from buildq.watchdog.alive import alive


def runs(job):
    """The job's process is alive and is still its tool (the build queue runner's own check, codeteam-buildq): a job
    file outlives its process, and the pid may since belong to something else (Kong, queue-sweeper F-1)."""
    if not alive(job.get("pid")) or not job.get("tool"):
        return False
    r = subprocess.run(["ps", "-ww", "-o", "command=", "-p", str(int(job["pid"]))], capture_output=True, text=True)
    return job["tool"] in r.stdout
