from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def deciders(t):
    """The sessions whose READY a move up needs."""
    return [t.orc_name(), *[x for x in (t.builder, t.guard) if x]]
