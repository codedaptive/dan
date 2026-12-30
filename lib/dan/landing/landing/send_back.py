from __future__ import annotations

import dan.landing.approval.storage as approval_storage
import dan.landing.folders.coordinators as folders_coordinators
from dan.landing.folders.retired_zone_set import retired_zone_set
from dan.landing.records.record_failure import record_failure
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def send_back(
    ports: LandingPorts, team: Team, member: dict, members: list[dict],
    failing: dict[str, list[str]], back: dict[str, list[str]], held: set[str],
) -> None:
    """Keep approval only for partners protected by a set and tell the coordinator why the member returns."""
    cid = member["change_id"]
    zone = member["zone"]
    if cid in failing or not (
        member.get("v55_set") or ports.zone_set(team, zone) or retired_zone_set(ports, team, zone)
    ):
        approval_storage.drop_approval(ports, team, zone, member["commit"])
    if cid in failing:
        message = (
            f"{cid} failed: {'; '.join(failing[cid])}; it comes back to the zone "
            "with the same change ID to fix and squash again"
        )
    else:
        zones = {other["change_id"]: other["zone"] for other in members}
        message = (
            f"{cid} comes back with its partner "
            + ", ".join(
                f"{zones[pcid]} {pcid}: "
                + ("held" if pcid in held else "failed at G7" if pcid in failing else "returned with its partner")
                for pcid in back[cid]
            )
            + "; it lands again with its partners once they are fixed and squashed again"
        )
    team.notify(folders_coordinators.zone_coordinator(team, zone), "REQUEST", message)
    record_failure(ports, team, [member], "combined-tests", message, failing[cid] if cid in failing else back[cid],
                   report_fault=cid == next(iter(failing), None))
