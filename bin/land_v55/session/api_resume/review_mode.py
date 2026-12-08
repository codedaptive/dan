from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def review_mode(t) -> str:
    """How code findings travel: "scripted" on a team whose landing tool approves (approval_mode), where the
    manifest's `review` is ignored because no seat reviews before the landing and every finding is fixed forward
    (SPEC v5.5 §21.1); else the manifest's top-level `review`, "send-back" (the default) or "fix-forward", and any
    other `review` value exits naming it."""
    if host.approval_mode(t) == "scripted":
        return "scripted"
    mode = t.m.get("review", "send-back")
    if mode not in ("send-back", "fix-forward"):
        host.sys.exit(f"review = {mode!r}: must be 'send-back' or 'fix-forward'")
    return mode
