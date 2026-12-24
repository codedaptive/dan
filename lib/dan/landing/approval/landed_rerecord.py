from __future__ import annotations

from dan.landing.approval.on_integration import on_integration
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def landed_rerecord(ports: LandingPorts, team: Team, change: str, change_id: str, current: str) -> str | None:
    """Keep a different landed commit for G8 if its patch matches; exit 5 if not (SPEC v5.5 §7 step 1, §8 step 4)."""
    landed = on_integration(ports, team, change_id)
    landed_commit = landed[1]["commit"] if landed else None
    if landed_commit is None or landed_commit == current:
        return None
    if not ports.workflow.unchanged_since(team.repo, current, landed_commit):
        die(
            ports,
            f"approve {change}: {change_id} is on integration at {landed_commit} in the landing {landed}; "
            "approve it again after that landing publishes or the squash is backed out",
        )
    return landed_commit
