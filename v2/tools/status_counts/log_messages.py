"""Orchestrator-designer message counts in a window, from the lines of general.log and the designers' own logs."""

from collections.abc import Iterable
from datetime import datetime, tzinfo

from status_counts.when import when


def log_messages(
    lines: Iterable[str],
    start: datetime,
    end: datetime,
    local_tz: tzinfo,
    orc: set[str],
    designer: set[str],
) -> dict:
    """{"orc_to_designer", "designer_to_orc"} over distinct non-RUNTIME lines whose local time is in [start, end).

    A line reads "<local time> | <sender> | <KIND> <recipient>[,<recipient>...] | <body>".
    """
    counts = {"orc_to_designer": 0, "designer_to_orc": 0}
    # An identical line counts once, so a message found in both general.log and a designer's log is not doubled.
    for line in {line.rstrip("\n") for line in lines}:
        parsed = _parse(line, local_tz)
        if parsed is None:
            continue
        moment, sender, kind, recipients = parsed
        if kind == "RUNTIME" or not start <= moment < end:
            continue
        if sender in orc and recipients & designer:
            counts["orc_to_designer"] += 1
        if sender in designer and recipients & orc:
            counts["designer_to_orc"] += 1
    return counts


def _parse(line: str, local_tz: tzinfo) -> tuple[datetime, str, str, set[str]] | None:
    parts = line.split(" | ", 3)
    if len(parts) < 3:
        return None
    moment = when(parts[0].strip(), local_tz)
    address = parts[2].split(None, 1)
    if moment is None or len(address) < 2:
        return None
    recipients = {name.strip() for name in address[1].split(",")}
    return moment, parts[1].strip(), address[0], recipients
