from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def published_wos(t, zone: str | None = None) -> frozenset[str]:
    """Every name in the wos list of the rows of the team's published log (read_published_rows), for v55_wo_finished
    and v55_req_finished. With zone None every row counts; with a zone, only rows whose own zone field equals it
    count, so a row with no zone or another zone names nothing. No root, or a log that is missing or cannot be read,
    names nothing; so does a line that is not valid JSON (nesting too deep to parse included), not a dict, or whose
    wos is missing or not a list, while the other lines still count. Only str entries count."""
    return frozenset(name for row in host.read_published_rows(t, zone)
                     if isinstance(wos := row.get("wos"), list) for name in wos if isinstance(name, str))
