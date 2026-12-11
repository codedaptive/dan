from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def flat(ref: str) -> str:
    """A whole branch name as a folder part: develop/1.1.x -> develop_1.1.x."""
    return ref.replace("/", "_")
