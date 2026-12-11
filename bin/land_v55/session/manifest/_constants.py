"""bin/codeteam's module-level values of its manifest section (settings, texts, caches), in its source order, kept in
one file rather than one each; bind writes every name in __all__ into bin/codeteam's namespace."""
from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

__all__ = ('_TEAM_LOCK',)

_TEAM_LOCK = None
