from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def addressed_to(line, names) -> bool:
    """True when a channel line's TO field names one of `names`.
    Line format: `date | from | TYPE to[,to...] | text`."""
    parts = [x.strip() for x in line.split("|")]
    if len(parts) < 3:
        return False
    head = parts[2].split(None, 1)
    return len(head) == 2 and bool(names & {x.strip() for x in head[1].split(",")})
