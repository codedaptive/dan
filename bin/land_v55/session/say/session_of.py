from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def session_of(t, team, word):
    """The session a name refers to: orc, a lane or an assistant."""
    w = word.strip()
    if w in ("orc", t.orc_name()):
        return "orc"
    if w in team["lanes"]:
        return w
    if w.startswith("Coord-") and w[6:] in team["lanes"]:
        return w[6:]
    if w in t.assistants:
        return w
    return None
