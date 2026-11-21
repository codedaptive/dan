"""wait_for_bootout: poll launchctl print until a job is unloaded, for codeteam_launchd.wait_for_bootout."""

host: object  # a live view of share/codeteam_launchd.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_launchd's behalf


def wait_for_bootout(target: str, *, run=None, sleep=None, polls: int = host.POLLS,
                     poll_s: float = host.POLL_S, timeout: float | None = None) -> bool:
    """Treat a non-zero print as unloaded; sleep only between prints."""
    run = run or host.subprocess.run
    sleep = sleep or host.time.sleep
    for attempt in range(polls):
        if host._launchctl(["launchctl", "print", target], run, timeout).returncode:
            return True
        if attempt < polls - 1:
            sleep(poll_s)
    return False
