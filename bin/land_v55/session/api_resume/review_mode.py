from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def review_mode(t) -> str:
    """How Kong's code findings travel: the manifest's top-level `review`, "send-back" (the default) or
    "fix-forward"; any other value exits naming it."""
    mode = t.m.get("review", "send-back")
    if mode not in ("send-back", "fix-forward"):
        host.sys.exit(f"review = {mode!r}: must be 'send-back' or 'fix-forward'")
    return mode
