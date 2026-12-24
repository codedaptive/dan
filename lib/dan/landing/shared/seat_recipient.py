from collections.abc import Mapping

from dan.manifest.seat_display import seat_display
from dan.manifest.seats import seat_name


def seat_recipient(m: Mapping, zone: str) -> str:
    if zone.startswith("docs:"):
        return seat_name(m, "docs")
    return seat_display(m, zone, (zone,))
