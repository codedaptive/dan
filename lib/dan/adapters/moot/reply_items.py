import re
from collections.abc import Callable, Mapping

from dan.model.team_memory_error import TeamMemoryError


def reply_items(tool: str, data: dict, key: str | None, fields: tuple[str, ...], *,
                readable: Mapping[str, Callable[[str], object]] | None = None) -> list[dict]:
    readable = readable or {}
    items = [data] if key is None else data.get(key)
    if not isinstance(items, list):
        raise TeamMemoryError(f"{tool}: missing or invalid {key}")
    for item in items:
        if not isinstance(item, dict):
            raise TeamMemoryError(f"{tool}: invalid item in {key}")
        for field in fields:
            value = item.get(field)
            if not isinstance(value, str) or (
                field == "event_time" and not re.match(r"\d{4}-\d{2}-\d{2}(?:\Z|T\d{2}:\d{2}:\d{2})", value)
            ) or (field in readable and readable[field](value) is None):
                raise TeamMemoryError(f"{tool}: missing or invalid {field} in {key or 'data'}")
    return items
