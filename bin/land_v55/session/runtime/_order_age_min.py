from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _order_age_min(t, n, name, now):
    """Minutes since lane n's work order `name` was last written, or None when it is missing or unreadable."""
    try:
        return (now - (t.ledger(n) / "orders" / f"{name}.md").stat().st_mtime) / 60
    except OSError:
        return None
