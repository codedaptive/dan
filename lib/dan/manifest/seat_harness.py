from __future__ import annotations

from collections.abc import Iterable, Mapping

from dan.model.errors import ManifestError
from dan.model.harness import Harness


def seat_harness(manifest: Mapping, key: str) -> str:
    value = _written(manifest, key)
    if value is None:
        return "claude_code"
    if value not in tuple(Harness):
        raise ManifestError(f"harness for seat {key!r} must be one of {', '.join(Harness)}, not {value!r}")
    return value


def _written(manifest: Mapping, key: str) -> object:
    if key == "orc":
        return manifest.get("orc_harness")
    assistant = _entry(manifest.get("assistants", ()), key)
    if assistant is not None:
        return assistant.get("harness")
    lane = _entry(manifest.get("lanes", ()), key) or {}
    if "harness" in lane:
        return lane["harness"]
    classes = manifest.get("lane_class", {}).values()
    return next((c.get("harness") for c in classes if key in c.get("lanes", ())), None)


def _entry(entries: Iterable[Mapping], key: str) -> Mapping | None:
    return next((entry for entry in entries if entry.get("name") == key), None)
