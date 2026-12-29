from collections.abc import Mapping

from dan.manifest.assistants_by_name import assistants_by_name


_HARNESSES = ("claude", "codex", "agy", "grok")


def harness_of(manifest: Mapping, seat: str) -> str:
    """Return the seat's `harness`, else the team's, else claude. An unknown value raises ValueError naming the seat."""
    seats = assistants_by_name(manifest) | {lane["name"]: lane for lane in manifest.get("lanes", ())}
    harness = seats.get(seat, {}).get("harness", manifest.get("harness", "claude"))
    if harness not in _HARNESSES:
        raise ValueError(f"seat {seat}: unknown harness {harness!r}, use claude, codex, agy or grok")
    return harness
