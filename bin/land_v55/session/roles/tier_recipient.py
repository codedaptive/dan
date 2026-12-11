from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tier_recipient(t):
    """Who hears that integration or the base branch moved, or that an integrate was
    discarded: the guard, or the orchestrator when the team has none."""
    return t.guard or t.orc_name()
