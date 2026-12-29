import json
from collections.abc import Callable

from dan.model.team_memory_error import TeamMemoryError

_SEARCH_LIMIT = 500
_GET_LIMIT = 50


def _owned_text(content: str, team_id: str) -> str | None:
    try:
        payload = json.loads(content)
    except ValueError:
        return None
    if not isinstance(payload, dict) or payload.get("team") != team_id:
        return None
    text = payload.get("text")
    return text if isinstance(text, str) else None


def read_handoff(items: Callable[..., list[dict]], key: str, team_id: str,
                 epoch: Callable[[str], float | None]) -> tuple[float, str] | None:
    hits = items("moot_memory_search", "results", ("memory_id", "subject"), query=key, limit=_SEARCH_LIMIT)
    if len(hits) >= _SEARCH_LIMIT:
        raise TeamMemoryError(f"moot_memory_search: results for {key} may be truncated at {_SEARCH_LIMIT}")
    positions = {hit["memory_id"]: i for i, hit in enumerate(hits) if hit["subject"] == key}
    ids = list(positions)
    memories = []
    for start in range(0, len(ids), _GET_LIMIT):
        memories += items("moot_memory_get", "memories", ("memory_id", "filed_at", "event_time", "content"),
                          readable={"filed_at": epoch}, memory_ids=ids[start:start + _GET_LIMIT])
    fetched = {memory["memory_id"] for memory in memories}
    if fetched - positions.keys():
        raise TeamMemoryError("moot_memory_get: unrequested memory_id in memories")
    if fetched != positions.keys():
        raise TeamMemoryError(f"moot_memory_get: incomplete fetch for {key}")
    owned = [(epoch(memory["filed_at"]), positions[memory["memory_id"]], text) for memory in memories
             if (text := _owned_text(memory["content"], team_id)) is not None]
    if not owned:
        return None
    filed, _, text = max(owned)
    return filed, text
