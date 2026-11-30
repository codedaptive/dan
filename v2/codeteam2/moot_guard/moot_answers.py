"""Whether moot answers for a session: its estate is mounted and the session's transcript has moot's tools."""
from pathlib import Path

from . import moot_call as _moot
from ._records import _records
from .constants import FILE_MEMORY


def moot_answers(transcript: str | Path) -> bool:
    """True when the transcript's tool deltas leave moot_file_memory connected and moot_estate_ping says mounted."""
    if not _file_memory_connected(transcript):
        return False
    ping = _moot.moot_call("moot_estate_ping", {})
    return isinstance(ping, dict) and isinstance(ping.get("data"), dict) and ping["data"].get("state") == "mounted"


def _file_memory_connected(transcript):
    """Fold the deferred_tools_delta attachments in file order; a missing or unreadable file is not connected."""
    names = set()
    for record in _records(transcript):
        delta = record.get("attachment") if record.get("type") == "attachment" else None
        if not isinstance(delta, dict) or delta.get("type") != "deferred_tools_delta":
            continue
        names |= set(delta.get("addedNames") or []) | set(delta.get("readdedNames") or [])
        names -= set(delta.get("removedNames") or [])
    return any(name.endswith(FILE_MEMORY) for name in names)
