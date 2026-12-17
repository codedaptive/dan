from __future__ import annotations


from dan.landing.folders.guards import integration_builder
from dan.manifest.reader import runs_ccjin
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def ready_to_builder(team: Team, zone: str, change_id: str, commit: str, when: str = "it waits to land") -> None:
    """After an approval is saved, one READY to the integration builder (integration_builder's session) naming
    zone/<zone>, the change and the commit, then `when` (when it lands), so she knows a squash waits to land. A team
    with no integration builder is told nothing; the approval stands either way."""
    builder = integration_builder(team)
    if builder is None:
        return
    team.notify(builder, "READY", f"approved {change_id} from zone/{zone} at {commit}: {when}")


def finding_receipt(ports: LandingPorts, team: Team, a) -> dict:
    if not runs_ccjin(team):
        return {}
    receipt = getattr(a, "receipt", None)
    return {"result_id": receipt} if receipt and receipt != "none" else {}
