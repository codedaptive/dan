"""unknown_revision: whether a resolve_revision error says the name names no change."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The texts resolve_revision's errors carry when the name names no one change (_ccwuji_commit): `change <prefix> names
# 0 squashes at refs/wuji/squash/`, and git rev-parse's `Needed a single revision` for a name that is not a change.
_UNKNOWN = (" names 0 squashes at refs/wuji/squash/", "Needed a single revision")


def unknown_revision(error: Exception) -> bool:
    """True when error's text is one of those unknown-name texts. Any other JjError (a broken config, a git failure
    whose text is none of them) gives False, so it stays a fault. It matches the text because resolve_revision raises
    a plain JjError; a subclass for an unknown name would be shared's change."""
    return any(mark in str(error) for mark in _UNKNOWN)
