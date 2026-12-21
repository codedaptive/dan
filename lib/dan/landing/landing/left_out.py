from dan.landing.approval.records import approval_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def left_out(
    ports: LandingPorts, team: Team, zone: str, change_id: str | None, commit: str | None, holds: dict
) -> str | None:
    if change_id is None:
        return f"left out {zone}: no squash out" if zone.startswith("docs:") else None
    prefix = f"left out {change_id} ({zone}):"
    if change_id in holds:
        return f"{prefix} held ({holds[change_id].get('because')}); land-hold {change_id} --release"
    if commit is None:
        return f"{prefix} other: its squash does not resolve to one commit"
    if approval_record(ports, team, zone, commit) is not None:
        return f"{prefix} approval stale at {commit}"
    return None
