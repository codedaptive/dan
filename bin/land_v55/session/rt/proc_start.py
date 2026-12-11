host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def proc_start(pid) -> str | None:
    """pid's start-time token, or None when no such process exists. A ps that fails any other way (cannot start,
    another exit code, no output for a live pid) raises RuntimeError naming the command and what it returned."""
    # Locale and zone are pinned so registering and checking print the same string; the token is compared as an
    # opaque string (one-second resolution), never parsed.
    cmd = ["ps", "-o", "lstart=", "-p", str(pid)]
    try:
        r = host.subprocess.run(cmd, capture_output=True, text=True, env={**host.os.environ, "LC_ALL": "C", "TZ": "UTC0"})
    except OSError as ex:
        raise RuntimeError(f"{' '.join(cmd)}: {ex}") from ex
    token = r.stdout.strip()
    if r.returncode == 0 and token:
        return token
    if r.returncode == 1 and not token and _gone(pid):
        return None
    raise RuntimeError(f"{' '.join(cmd)}: exit {r.returncode}, stdout {token!r}, stderr {r.stderr.strip()!r}")


def _gone(pid) -> bool:
    """True when kill(pid, 0) finds no such process. ps exits 1 both for that and for other errors, so its exit
    alone does not prove absence; a PermissionError means the process exists under another user."""
    try:
        host.os.kill(int(pid), 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        pass
    return False
