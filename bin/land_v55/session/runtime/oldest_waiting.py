from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def oldest_waiting(t, n):
    """mtime of the oldest message waiting for n: the line is first come, first served."""
    times = []
    for f in host.waiting_files(t, n):
        try:
            times.append(f.stat().st_mtime)
        except OSError:
            pass
    return min(times) if times else None
