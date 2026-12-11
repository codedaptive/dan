"""The agent list a session has, replayed from its transcript's agent listings."""
from collections.abc import Iterable, Mapping
import datetime as dt


def _epoch(stamp: object) -> float | None:
    try:
        return dt.datetime.fromisoformat(stamp).timestamp()
    except (TypeError, ValueError):
        return None


def initial_agents(records: Iterable[Mapping], since: float, base: Iterable[str] | None = None) -> set[str] | None:
    """Every agent_listing_delta replayed in order: an initial one resets the list to its addedTypes, any other adds
    and removes on the current list. Before the first initial one the list is `base`, or unknown when base is None,
    so deltas change nothing. A resumed session keeps its transcript and writes no first listing, only change lines
    (none when its list is unchanged), so the list is returned when some listing (initial or not) is at or after
    `since`; otherwise None."""
    listed = None if base is None else set(base)
    seen = False
    for r in records:
        at = _epoch(r.get("timestamp"))
        att = r.get("attachment")
        if at is None or not isinstance(att, Mapping) or att.get("type") != "agent_listing_delta":
            continue
        seen = seen or at >= since
        if att.get("isInitial"):
            listed = set(att.get("addedTypes") or ())
        elif listed is not None:
            listed = (listed | set(att.get("addedTypes") or ())) - set(att.get("removedTypes") or ())
    return listed if seen else None
