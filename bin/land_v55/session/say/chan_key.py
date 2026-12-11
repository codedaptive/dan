from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def chan_key(t, team, path: Path) -> str:
    """The channel a record log belongs to."""
    if path == t.general:
        return "general"
    for n in team["lanes"]:
        if path == t.lane_channel(n):
            return f"lane:{n}"
    for a in t.assistants:
        if path == t.assistant_channel(a):
            return f"assistant:{a}"
        for o in t.assistant_links(a):
            if path == t.assistant_link_channel(a, o):
                return f"alink:{a}:{o}"
    for o in t.links:
        if path == t.link_channel(o):
            return f"link:{o}"
    return "other"
