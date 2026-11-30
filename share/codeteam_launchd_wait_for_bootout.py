"""wait_for_bootout: poll launchctl print until a job is unloaded, for codeteam_launchd.wait_for_bootout."""

host: object  # a live view of share/codeteam_launchd.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_launchd's behalf


def wait_for_bootout(target: str, *, run=None, sleep=None, poll_s: float = host.POLL_S) -> bool:
    """Return True once a print exits non-zero (the job is unloaded); sleep only between prints.

    No cap on the polls: the caller waits for launchd to finish the bootout. Always True, so a caller that tests the
    result reads an unloaded job.
    """
    run = run or host.subprocess.run
    sleep = sleep or host.time.sleep
    while not host._launchctl(["launchctl", "print", target], run).returncode:
        sleep(poll_s)
    return True
