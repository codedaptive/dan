from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def approval_mode(t) -> str:
    """Who approves a squash before it lands (SPEC v5.5 §21.1): the manifest's `[land] approval`, "kong" (unset, or
    "kong": Kong reviews and approves) or "scripted" (the landing tool approves); any other value exits naming it."""
    mode = t.m.get("land", {}).get("approval", "kong")
    if mode not in ("kong", "scripted"):
        host.sys.exit(f"[land] approval = {mode!r}: must be 'kong' or 'scripted'")
    return mode
