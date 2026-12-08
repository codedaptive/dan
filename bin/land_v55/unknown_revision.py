"""unknown_revision: whether a resolve_revision error says the name names no change."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The texts resolve_revision's errors carry when the name names no one change. History "jj": jj's own ``Revision `<name>`
# doesn't exist``, and resolve_revision's `cannot resolve <name> to one change` (the set is empty or holds several).
# History "ccwuji" (_ccwuji_commit): `change <prefix> names 0 squashes at refs/wuji/squash/`, and git rev-parse's
# `Needed a single revision` for a name that is not a change.
_UNKNOWN = ("doesn't exist", " names 0 squashes at refs/wuji/squash/", "Needed a single revision")


def unknown_revision(error: Exception) -> bool:
    """True when error's text is one of those unknown-name texts. Any other JjError (a jj too old for
    require_version, a broken config, a jj or git failure whose text is none of them) gives False, so it stays a
    fault. It matches the text because resolve_revision raises a plain JjError; a subclass for an unknown name would
    be shared's change."""
    text = str(error)
    if "doesn't exist" in text and "Revision `" not in text:
        return False
    return text.startswith("cannot resolve ") or any(mark in text for mark in _UNKNOWN)
