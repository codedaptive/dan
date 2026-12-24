"""The name a team gives one of its seats, read from the manifest's `[seats]` table (SPEC v5.5 §24.3).

`seat_name` is the one lookup of a seat's name in the `[seats]` table. A key the manifest leaves out takes its
default; a zone's coordinator is `<coordinator>-<zone>`.
"""

from collections.abc import Mapping

from dan.model.errors import ManifestError

_DEFAULTS = {
    "orchestrator": "Orchestrator",
    "designer": "Designer",
    "reviewer": "Reviewer",
    "lander": "Lander",
    "publisher": "Publisher",
    "security_reviewer": "Security reviewer",
    "coordinator": "Coordinator",
    "docs": "Docs",
}


def _seats(manifest: Mapping) -> Mapping:
    seats = manifest.get("seats", {})
    if not isinstance(seats, Mapping):
        raise ManifestError(f"manifest key 'seats' must be a table, not {type(seats).__name__}")
    return seats


def seat_name(manifest: Mapping, seat: str, zone: str | None = None) -> str:
    """Return the seat's name from `manifest["seats"]` or its default; `coordinator` with a zone gets `-<zone>`."""
    if seat not in _DEFAULTS:
        raise ValueError(f"unknown seat key: {seat!r}")
    name = _seats(manifest).get(seat, _DEFAULTS[seat])
    if seat == "coordinator" and zone is not None:
        return f"{name}-{zone}"
    return name


def loop_seat_name(m: Mapping, seat: str, zone: str | None = None) -> str:
    """The loop treats an empty seat name as an omitted setting."""
    seats = {key: name for key, name in _seats(m).items() if name}
    return seat_name({**m, "seats": seats}, seat, zone)
