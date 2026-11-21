"""bootstrap: launchctl bootstrap with one retry after a pause, for codeteam_launchd.bootstrap."""

host: object  # a live view of share/codeteam_launchd.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_launchd's behalf


def bootstrap(domain: str, plist, *, run=None, sleep=None, retry_s: float = host.RETRY_S,
              timeout: float | None = None) -> str | None:
    """Return None on success, or the second failure's stripped stderr."""
    run = run or host.subprocess.run
    sleep = sleep or host.time.sleep
    result = host._launchctl(["launchctl", "bootstrap", domain, str(plist)], run, timeout)
    if result.returncode == 0:
        return None
    sleep(retry_s)
    result = host._launchctl(["launchctl", "bootstrap", domain, str(plist)], run, timeout)
    if result.returncode == 0:
        return None
    return (result.stderr or "").strip()
