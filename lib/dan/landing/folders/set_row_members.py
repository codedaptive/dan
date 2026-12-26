from __future__ import annotations

from dan.landing.folders.member_joined import member_joined
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_row_members(ports: LandingPorts, team: Team, record_set: dict, row: dict) -> tuple[set[str], set[str]]:
    unjoined = {f"{member['zone']}:{member['wo']}" for member in record_set["members"]
                if not member_joined(ports, team, member["zone"], member["wo"])}
    return {patch.rpartition("@")[0] for patch in row["patches"]}, unjoined
