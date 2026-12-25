"""Decide which integration tests each reached zone is asked for."""
from collections.abc import Sequence


def asked_kinds(zones: Sequence[str], changed: set[str], selector: str | None) -> dict[str, str | None]:
    """Each zone once, in first-seen order: None for its whole integration group, else the RIT `selector`."""
    return {zone: None if selector is None or zone in changed else selector for zone in zones}
