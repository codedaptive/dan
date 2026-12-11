"""The home folders of a team's seats: the `home` of every [[assistants]] and [[lanes]] entry in its manifest."""
from pathlib import Path


def seat_homes(config: dict) -> list[Path]:
    return [Path(seat["home"]).expanduser() for seat in [*config.get("assistants", []), *config.get("lanes", [])]
            if "home" in seat]
