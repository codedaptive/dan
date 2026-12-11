"""Orchestrator-designer message counts in a window, from the rows of the team's message store."""

from collections.abc import Iterable, Mapping
from datetime import datetime, timezone

from status_counts.when import when


def store_messages(
    rows: Iterable[Mapping], start: datetime, end: datetime, orc: set[str], designer: set[str]
) -> dict:
    """{"orc_to_designer", "designer_to_orc"} over non-RUNTIME rows whose ts is in [start, end).

    The store holds one row per target, so each row counts on its own.
    """
    counts = {"orc_to_designer": 0, "designer_to_orc": 0}
    for row in rows:
        moment = when(row["ts"], timezone.utc)
        if row["kind"] == "RUNTIME" or moment is None or not start <= moment < end:
            continue
        sender, target = row["sender"], row["target"]
        if sender in orc and target in designer:
            counts["orc_to_designer"] += 1
        if sender in designer and target in orc:
            counts["designer_to_orc"] += 1
    return counts
