from __future__ import annotations

import dan.landing.publication.followups as publication_followups
from dan.landing.records.request_record import request_record
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_failure(
    ports: LandingPorts, team: Team, members: list[dict], step: str, reason: str, evidence: list[str]
) -> None:
    """Keep why the landing failed on each request of the members' squashes, which are then not published."""
    for member in members:
        commit = member.get("commit")
        wos = publication_followups.squash_wos(ports, team.repo, commit) if commit else None
        for wo in wos or ():
            if found := request_record(ports, team, member["zone"], wo):
                path, record = found
                record.pop("published", None)
                record["failure"] = {"step": step, "reason": reason, "evidence": evidence}
                save_record(ports, path, record)
