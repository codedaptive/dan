from __future__ import annotations

import sys
from pathlib import Path

from dan.manifest.landing import jin2
from dan.manifest.reader import runs_ccjin
from dan.ports.session import RuntimePorts


def role_jin_version(t) -> int | None:
    """Jin 2 selects its own tests even without the Jin 1 root file marker."""
    if jin2(t.m):
        return 2
    return 1 if runs_ccjin(t) else None


def approval_mode(t) -> str:
    """Who approves a squash before it lands (SPEC v5.5 §21.1): the manifest's `[land] approval`, "kong" (unset, or
    "kong": Kong reviews and approves) or "scripted" (the landing tool approves); any other value exits naming it."""
    mode = t.m.get("land", {}).get("approval", "kong")
    if mode not in ("kong", "scripted"):
        sys.exit(f"[land] approval = {mode!r}: must be 'kong' or 'scripted'")
    return mode


def review_mode(t) -> str:
    """How code findings travel: "scripted" on a team whose landing tool approves (approval_mode), where the
    manifest's `review` is ignored because no seat reviews before the landing and every finding is fixed forward
    (SPEC v5.5 §21.1); else the manifest's top-level `review`, "send-back" (the default) or "fix-forward", and any
    other `review` value exits naming it."""
    if approval_mode(t) == "scripted":
        return "scripted"
    mode = t.m.get("review", "send-back")
    if mode not in ("send-back", "fix-forward"):
        sys.exit(f"review = {mode!r}: must be 'send-back' or 'fix-forward'")
    return mode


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
