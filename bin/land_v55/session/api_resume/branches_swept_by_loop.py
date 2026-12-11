from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def branches_swept_by_loop(t: Team) -> bool:
    """A team on codeteam v2 has its branch sweep in its loop's hourly backup (`sweep-branches`, after the push, or
    alone when the loop pushes nothing: backup off, no origin; D464), not in cron's `sweep`: git reaches GitHub from
    the loop, and from cron it has not since 2026-11-13 14:10 ("could not read Username for 'https://github.com':
    Device not configured", every team, D452)."""
    return (t.home / "v2" / "up").exists()
