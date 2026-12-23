from __future__ import annotations

import dan.landing.landing.membership as landing_membership
from dan.landing.findings.fix_forward import fix_forward
from dan.landing.owners.paths import fix_forward_owner
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def g7_fix_forward(ports: LandingPorts, team: Team, rec: dict, where: str | None, failure: str) -> str:
    """File a G7 failure of the landing rec that goes back to no squash, and return the finding's id. With where
    (`<path>:<line>`), no squash changes a line on its path, it fails on the base too and the landing publishes
    (off_path_fix_forward), and it goes to the path's fix-forward owner (fix_forward_owner: orc when no zone holds it or
    zones tie). With where None, the failure names no place and no
    removed item, so it lies on no squash: it goes to orc, filed at where "G7". Either way it is filed by "G7" in
    findings/<first member's change ID>.json (a batch record has no change ID of its own) with the fields
    change_finding writes, holds nothing, and the owner's coordinator gets one REQUEST starting `FIX-FORWARD <id> |`,
    so Team.notify logs it and finding-drop can withdraw it. An open G7 finding for the same failure (a G7 rerun's
    verdict) is the answer instead: no row and no message.
    The same failure is the same where, or, for a placeless one, where "G7" and the same what."""
    owner = "orc" if where is None else fix_forward_owner(ports, team, where.rsplit(":", 1)[0])
    members = landing_membership.landing_members(rec)
    if where is None:
        why = (
            f"G7 failure that names no place: {failure} | It lies on no squash, so nothing goes back for it and it "
            "holds nothing"
        )
    else:
        why = (
            f"{where} failed in G7: {failure} | No squash in the landing changes a line on its path and it fails "
            "on the base too, so nothing goes back and the landing lands through G8"
        )
    fid, created = fix_forward(
        ports, team, by="G7", key=members[0]["change_id"], commit=members[0]["commit"],
        owner=owner, where=where, what=failure,
        why=f"landing {', '.join(member['change_id'] for member in members)} | {why}",
    )
    if not created:
        return fid
    if where is None:
        ports.emit(f"placeless G7 failure ({failure}): to zone/orc as {fid}")
    else:
        ports.emit(f"no squash in the batch lies on {where}'s path: back to zone/{owner} as {fid}")
    return fid
