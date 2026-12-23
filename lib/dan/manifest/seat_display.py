from collections.abc import Collection, Mapping

from dan.manifest.seats import seat_name


def seat_display(manifest: Mapping[str, object], key: str, lanes: Collection[str]) -> str:
    if key == "orc":
        return seat_name(manifest, "orchestrator")
    return seat_name(manifest, "coordinator", key) if key in lanes else key
