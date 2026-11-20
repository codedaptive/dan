"""The agent list a session started with, read from its transcript's records."""
from collections.abc import Iterable, Mapping
import datetime as dt


def _epoch(stamp: object) -> float | None:
    try:
        return dt.datetime.fromisoformat(stamp).timestamp()
    except (TypeError, ValueError):
        return None


def initial_agents(records: Iterable[Mapping], since: float) -> set[str] | None:
    """The agents listed by the last initial agent_listing_delta at or after `since`, with the later deltas'
    additions and removals applied; None when no initial listing was written since then. A resume or a compaction
    writes a new initial listing into the same transcript, so each one starts the list over."""
    listed = None
    for r in records:
        at = _epoch(r.get("timestamp"))
        att = r.get("attachment")
        if at is None or at < since or not isinstance(att, Mapping) or att.get("type") != "agent_listing_delta":
            continue
        if att.get("isInitial"):
            listed = set(att.get("addedTypes") or ())
        elif listed is not None:
            listed = (listed | set(att.get("addedTypes") or ())) - set(att.get("removedTypes") or ())
    return listed
