from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def session_of(t, team, word):
    """The session a name refers to: "orc", a lane key or an assistant key, spelled
    as the team spells it, so t.inbox of it is the real inbox. Names match without
    regard to case. None when the name is no session."""
    w = word.strip().lower()
    if w in ("orc", t.orc_name().lower()):
        return "orc"
    lanes = {k.lower(): k for k in team["lanes"]}
    if w in lanes:
        return lanes[w]
    if w.startswith("coord-") and w[6:] in lanes:
        return lanes[w[6:]]
    return {k.lower(): k for k in t.assistants}.get(w)
