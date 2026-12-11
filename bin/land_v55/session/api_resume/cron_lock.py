from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cron_lock(t, wait=True):
    """The lock wake and tick share, so neither saves a stale registry over the
    other. Held until the process exits. With wait=False, None when it is held."""
    import fcntl
    f = open(host.registry_file(t).parent / "cron.lock", "a")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
    except BlockingIOError:
        f.close()
        return None
    return f
