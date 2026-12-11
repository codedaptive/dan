from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def awaited(t: Team, n: str) -> set[str]:
    """Read features recorded by cmd_await and cleared by tell_waiting_lanes; missing or unreadable means none."""
    try:
        return set(host.await_file(t, n).read_text().split())
    except OSError:
        return set()
