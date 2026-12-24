from __future__ import annotations

from dan.landing.land_files import PUBLISHED_MARK


def raised_record(movers: set[str], marked: set, previous: dict, ended: set[str]) -> dict:
    """The MOVES_FILE values for the movers when a publish's moves raised, PUBLISHED_MARK before each for a zone in
    marked. A zone in ended (the library returned its move without a failure) is left out when previous lacks it, and is "pending" when its
    previous value (PUBLISHED_MARK stripped) is "running". Any other zone is "failed-after-publish" when that value is
    "running" or a failure, else "pending"."""
    kept = {}
    for zone in movers:
        if zone in ended and zone not in previous:
            continue
        state = previous.get(zone)
        state = state.removeprefix(PUBLISHED_MARK) if isinstance(state, str) else ""
        failed = state.startswith("failed") or (state == "running" and zone not in ended)
        kept[zone] = (PUBLISHED_MARK if zone in marked else "") + ("failed-after-publish" if failed else "pending")
    return kept
