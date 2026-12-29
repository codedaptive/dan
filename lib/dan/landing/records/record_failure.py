from __future__ import annotations

import dan.landing.publication.followups as publication_followups
from dan.landing.land_files import INTEGRATION_FOLDER
from dan.landing.landing.refusal_fault import refusal_fault
from dan.landing.records.request_record import request_record
from dan.landing.shared.records import save_record
from dan.model.text_without_credentials import text_without_credentials
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_failure(
    ports: LandingPorts, team: Team, members: list[dict], step: str, reason: str, evidence: list[str],
    *, report_fault: bool = True,
) -> None:
    """Keep why the landing failed on each request of the members' squashes, which are then not published."""
    if report_fault:
        refusal_fault(ports, team, team.root / INTEGRATION_FOLDER, text_without_credentials(f"{step}: {reason}"), 0)
    for member in members:
        commit = member.get("commit")
        wos = publication_followups.squash_wos(ports, team.repo, commit) if commit else None
        for wo in wos or ():
            if found := request_record(ports.files, team.dir / "wo", member["zone"], wo):
                path, record = found
                record.pop("published", None)
                record["failure"] = {"state": "failed", "step": step, "reason": reason, "evidence": evidence}
                save_record(ports, path, record)
