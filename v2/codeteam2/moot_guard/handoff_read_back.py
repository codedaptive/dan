"""Whether a session's handoff filed under `key` since a time reads back from moot."""
import datetime as dt
import json
from pathlib import Path

from . import moot_call as _moot
from ._records import _records
from .constants import FILE_MEMORY


def handoff_read_back(transcript: str | Path, key: str, since: float) -> bool:
    """True when the last moot_file_memory call at `key` at or after `since` gave a memory_id moot_memory_get returns."""
    # Assistant and user records only: other records (api-request blobs among them) do not count.
    records = [r for r in _records(transcript) if r.get("type") in ("assistant", "user")]
    use_id = None
    for record in records:
        if record["type"] == "assistant" and _at_or_after(record, since):
            use_id = next((block.get("id") for block in _blocks(record) if _files_at(block, key)), use_id)
    if use_id is None:
        return False
    memory_id = next((_memory_id(block.get("content")) for record in records if record["type"] == "user"
                      for block in _blocks(record)
                      if block.get("type") == "tool_result" and block.get("tool_use_id") == use_id), None)
    if not memory_id:
        return False
    got = _moot.moot_call("moot_memory_get", {"memory_id": memory_id})
    return isinstance(got, dict) and bool(got.get("data"))


def _at_or_after(record, since):
    try:
        return dt.datetime.fromisoformat(record["timestamp"]).timestamp() >= since
    except (KeyError, TypeError, ValueError):
        return False


def _blocks(record):
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []


def _files_at(block, key):
    tool_input = block.get("input")
    return (block.get("type") == "tool_use" and str(block.get("name", "")).endswith(FILE_MEMORY)
            and isinstance(tool_input, dict) and tool_input.get("location") == key)


def _memory_id(content):
    """The data.memory_id a moot_file_memory tool_result carries: a JSON string, or text blocks holding it."""
    if isinstance(content, list):
        content = "".join(block.get("text", "") for block in content
                          if isinstance(block, dict) and block.get("type") == "text")
    try:
        data = json.loads(content).get("data")
    except (TypeError, ValueError, AttributeError):
        return None
    return data.get("memory_id") if isinstance(data, dict) else None
