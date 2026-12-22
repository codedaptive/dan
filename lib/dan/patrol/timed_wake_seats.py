from collections.abc import Callable

from dan.manifest.timed_wake import timed_wake_min
from dan.model.errors import ManifestError


def timed_wake_seats(team, on_error: Callable[[str, ManifestError], None] | None = None) -> dict[str, int]:
    assistants = getattr(getattr(team, "data", None), "assistants", None) or {}
    seats = {}
    for name, entry in assistants.items():
        try:
            minutes = timed_wake_min(entry)
        except ManifestError as error:
            if on_error is not None:
                on_error(name, error)
            continue
        if minutes is not None:
            seats[name] = minutes
    return seats
