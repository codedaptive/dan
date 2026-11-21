from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def wait_for_exit(sid, timeout=15.0):
    """LIFTED idea (wait_for_process_exit): confirm the session is gone
    before its worktree is removed."""
    end = host.time.time() + timeout
    while host.time.time() < end:
        if not host.session_live(sid):
            return True
        host.time.sleep(0.5)
    return False
