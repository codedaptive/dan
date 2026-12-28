from __future__ import annotations

import json


def lock_holder_pid(text: str) -> int | None:
    try:
        holder = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if isinstance(holder, dict) and type(holder.get("pid")) is int:
        return holder["pid"]
    return None
