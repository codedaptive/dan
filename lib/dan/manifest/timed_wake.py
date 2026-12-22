from __future__ import annotations

from collections.abc import Mapping

from dan.model.errors import ManifestError


def timed_wake_min(assistant: Mapping) -> int | None:
    if "timed_wake_min" not in assistant:
        return None
    value = assistant["timed_wake_min"]
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    raise ManifestError(
        f"[[assistants]] {assistant.get('name', 'entry with no name')}: "
        f"timed_wake_min = {value!r}: needs a positive integer of minutes"
    )
