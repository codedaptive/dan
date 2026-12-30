"""designer_note: one advisory NOTE on a filed finding to the team's designer (spec v5.5 §9 step 7)."""

from dan.landing.queue.followups import designer_session
from dan.ports.team import LandingTeam as Team


def designer_note(team: Team, fid: str, detail: str, fix: str = "") -> None:
    """NOTE the designer, or the orchestrator when the team has none, with "FIX-FORWARD <fid> | <detail>", then `fix`
    (the command it goes up with once authorized) when given, then the command that drops the finding."""
    authorized = f" If authorized, it goes up with {fix}." if fix else ""
    team.notify(
        designer_session(team),
        "NOTE",
        f"FIX-FORWARD {fid} | {detail}{authorized} "
        f"Not real: codeteam-land {team.manifest} finding-drop {fid} --reason <why>.",
    )
