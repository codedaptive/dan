"""reinstall: boot out and reload a launchd job, for codeteam_launchd.reinstall."""

host: object  # a live view of share/codeteam_launchd.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_launchd's behalf


def reinstall(label: str, plist, uid: int, *, run=None, sleep=None,
              poll_s: float = host.POLL_S, retry_s: float = host.RETRY_S) -> host.ReinstallResult:
    """Boot out a job, wait for it to unload, then bootstrap it again."""
    run = run or host.subprocess.run
    sleep = sleep or host.time.sleep
    target = f"gui/{uid}/{label}"
    host._launchctl(["launchctl", "bootout", target], run)
    host.wait_for_bootout(target, run=run, sleep=sleep, poll_s=poll_s)
    error = host.bootstrap(f"gui/{uid}", plist, run=run, sleep=sleep, retry_s=retry_s)
    if error is not None:
        return host.ReinstallResult(False, f"launchctl bootstrap failed: {error}")
    return host.ReinstallResult(True)
