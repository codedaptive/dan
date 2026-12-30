"""What a standing seat does to recover before it acts on mail."""
from pathlib import Path

_RECOVERY_STEPS = (
    "Before you act on any mail, recover this seat's state, in this order. "
    "(1) Read your role, then your mission or current milestone, then your handoff if one exists. "
    "(2) Read your MOOT history: your journal, your last handoff memory and the facts for your open subjects. "
    "(3) When that recall is incomplete, unavailable or fails, even with no handoff, fall back to the previous local "
    "transcript you are authorized to read that is of this same team AND this same seat. Verify both from the "
    "transcript itself (its team manifest or folders, and its seat name), and skip every candidate that is another "
    "team's, another seat's or that you cannot verify; a team's display name alone does not identify it. If there is "
    "no prior local work, continue from your role, mission and the current records. "
    "Then reconcile with what is true now: newer instructions in your channel, the repository, the landing records, "
    "your open folders and your running agents. Where they differ, go by the newer and report the differences in your "
    "first message. A hold, a freeze or a pending answer stays in force until whoever set it lifts it. Never repeat a "
    "completed action (a message sent, a join, a squash, a finding filed, a decision recorded): read its result "
    "instead. Only then take up your mail."
)


def cold_start_recovery(team: str, seat: str, *, handoff: Path | None = None, next_handoff: Path | None = None,
                        manifest: Path | str | None = None) -> str:
    """The recovery instructions for seat `seat` of team `team`. `handoff` is the earlier handoff found, None when
    there is none; `next_handoff` is where the next one belongs; `manifest` tells apart teams of one name."""
    identity = f"{team} (manifest {manifest})" if manifest else team
    found = f"The earlier handoff is {handoff}." if handoff else "No earlier handoff file was found; do not assume one."
    parts = [f"This is seat {seat} of team {identity}.", found, _RECOVERY_STEPS]
    if next_handoff:
        parts.append(f"Write your next handoff to {next_handoff}.")
    return " ".join(parts)
