from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def session_live(sid) -> bool:
    return host.subprocess.run(["pgrep", "-f", sid], capture_output=True).returncode == 0
