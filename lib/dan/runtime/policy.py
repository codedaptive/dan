from __future__ import annotations

import sys
from pathlib import Path

from dan.ports.session import RuntimePorts


def approval_mode(t) -> str:
    """Who approves a squash before it lands (SPEC v5.5 §21.1): the manifest's `[land] approval`, "kong" (unset, or
    "kong": Kong reviews and approves) or "scripted" (the landing tool approves); any other value exits naming it."""
    mode = t.m.get("land", {}).get("approval", "kong")
    if mode not in ("kong", "scripted"):
        sys.exit(f"[land] approval = {mode!r}: must be 'kong' or 'scripted'")
    return mode


def review_mode(t) -> str:
    """Scripted approval returns "scripted" regardless of `review` (SPEC v5.5 §21.1).
    Otherwise only top-level `review = "fix-forward"` selects "fix-forward"; unset,
    "fold" and all other values return "send-back" without exiting (§24.1)."""
    if approval_mode(t) == "scripted":
        return "scripted"
    return "fix-forward" if t.m.get("review") == "fix-forward" else "send-back"


def history_problem(ports: RuntimePorts, manifest: Path) -> str | None:
    """Why the manifest at path manifest names a `[land] history` codeteam cannot run, or None for an absent or
    "ccwuji" history: Workflow.history reads it and refuses any other value, or a `land` that is not a
    table, with a JjError whose message is the answer."""
    from dan.model.errors import JjError

    try:
        ports.history(str(manifest))
    except JjError as error:
        return str(error)
    return None
