from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def published_times(t, zone: str | None = None) -> dict[str, datetime]:
    """{name: when it was first published} for every str name in the wos list of the published log's rows
    (read_published_rows, with zone as there): the earliest "time" of the rows naming it. A row whose time is missing,
    not a str, not an ISO time or naive (no UTC offset) names nothing, as does a row whose wos is not a list."""
    times: dict[str, datetime] = {}
    for row in host.read_published_rows(t, zone):
        wos, when = row.get("wos"), row.get("time")
        if not isinstance(wos, list) or not isinstance(when, str):
            continue
        try:
            when = host.datetime.fromisoformat(when)
        except ValueError:
            continue
        if when.utcoffset() is None:
            continue
        for name in wos:
            if isinstance(name, str) and (name not in times or when < times[name]):
                times[name] = when
    return times
