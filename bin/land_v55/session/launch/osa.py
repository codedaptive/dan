from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def osa(script) -> bool:
    return host.subprocess.run(["osascript", "-e", script], capture_output=True).returncode == 0
