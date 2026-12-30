from __future__ import annotations

from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def attempt_entry(ports: LandingPorts, team: Team, predecessor: str, successor: str):
    """The one rejection entry of predecessor that may be cut (SPEC-promotion-client §3.2 item 4). successor is the
    only one accepted, and is what lets an entry it has already consumed be read again."""
    history = getattr(ports, "rejection_history", None)
    if history is None:
        refuse_feature(ports, f"wo-cut --attempt-of {predecessor}: rejection-history-unavailable: this program has no "
                              "rejection history to read", "rejection-history-unavailable")
    entry = history.entry_for_order(predecessor, team_root=team.root, successor=successor)
    saved = entry.outcome.successor
    what = f"wo-cut --attempt-of {predecessor}: submission {entry.submission_id}"
    if entry.outcome.disposition == "refer" and not entry.authorization:
        die(ports, f"{what} is referred and the designer has not authorized it")
    if successor != saved:
        die(ports, f"{what} has successor {saved}, not {successor}")
    if entry.consumed_by not in (None, saved):
        die(ports, f"{what} was already cut as {entry.consumed_by}, not {saved}")
    return entry
