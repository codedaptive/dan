"""One transcript's cache reads per ask (SPEC tatertot stage 4, 4.1 counting); cache_read_count.py is its CLI."""
from typing import Callable

from prompt_text import prompt_text


def count(records: list[dict], is_ask: Callable[[dict], bool]) -> list[dict]:
    """Segments of one transcript's records in file order: a lead-in when records come before the first ask, then
    one per ask. Each holds the ask's timestamp and first line, its assistant calls and their summed cache reads.
    Claude Code writes one assistant record per content block, so records sharing a message id are one call."""
    segments = []
    seen = set()
    for record in records:
        if record.get("type") == "user" and is_ask(record):
            segments.append({"lead_in": False, "timestamp": record.get("timestamp"),
                             "first_line": prompt_text(record).split("\n", 1)[0], "calls": 0,
                             "cache_read_input_tokens": 0})
            continue
        if not segments:
            segments.append({"lead_in": True, "timestamp": None, "first_line": None, "calls": 0,
                             "cache_read_input_tokens": 0})
        if record.get("type") != "assistant":
            continue
        message = record.get("message", {})
        mid = message.get("id")
        if mid is not None and mid in seen:
            continue
        seen.add(mid)
        segments[-1]["calls"] += 1
        segments[-1]["cache_read_input_tokens"] += (message.get("usage") or {}).get("cache_read_input_tokens", 0)
    return segments
