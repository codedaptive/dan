from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def reserve_terminal_launch_slot(stamp: Path = None):
    """LIFTED: block until enough time has passed since the last launch,
    then claim the next slot. The lock is held while sleeping so pacing
    stays monotonic across concurrent callers.

    Adapted: the orchestrator wakes lanes one command at a time, so the
    last launch time is also kept in a stamp file under an flock, which
    paces launches across separate codeteam processes."""
    with host._terminal_launch_lock:
        if stamp is None:
            wait = host.TERMINAL_LAUNCH_MIN_INTERVAL_SECONDS - (host.time.monotonic() - host._last_terminal_launch)
            if host._last_terminal_launch and wait > 0:
                host.time.sleep(wait)
            host._last_terminal_launch = host.time.monotonic()
            return
        import fcntl
        stamp.parent.mkdir(parents=True, exist_ok=True)
        with open(stamp, "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            try:
                last = float(f.read().strip() or 0)
            except ValueError:
                last = 0.0
            wait = host.TERMINAL_LAUNCH_MIN_INTERVAL_SECONDS - (host.time.time() - last)
            if wait > 0:
                host.time.sleep(wait)
            f.seek(0)
            f.truncate()
            f.write(str(host.time.time()))
