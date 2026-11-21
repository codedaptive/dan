from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def watcher_running(t, n) -> bool:
    """True when a `watch` for session n is running (read-only process scan)."""
    out = host.subprocess.run(["ps", "-axo", "args="], capture_output=True, text=True).stdout
    return any(f" watch {t.manifest} {n}" in f" {line} " and "--now" not in line for line in out.splitlines())
