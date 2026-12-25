from __future__ import annotations

import sys
from pathlib import Path

from dan.landing.folders.unheld_findings import unheld_findings
from dan.landing.shared.commands import now
from dan.landing.shared.findings import hold_security_findings, security_findings
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def save_joined(ports: LandingPorts, team: Team, rec: dict) -> tuple[list[dict], list[str]]:
    """Save the record as joined, holding the folder's security findings that no earlier join held (unheld_findings)
    and adding their [where, text] pairs to the record's "findings_held"; a save that raises takes them back out of the
    held file. Returns the new findings and the hold's sentence on each. Findings that cannot be read are one stderr
    line and leave "findings_held" as it was, so the folder's removal reads them again."""
    rec["joined"] = now(ports)
    findings = []
    try:
        findings = unheld_findings(rec, security_findings(ports, Path(rec["tree"])))
        rec["findings_held"] = [*rec.get("findings_held", []),
                                *([finding.get("where"), finding.get("text")] for finding in findings)]
    except Exception as error:
        print(f"{rec['wo']}: joined, but its security findings cannot be read: {error}; its removal reads them again",
              file=sys.stderr)
    with hold_security_findings(ports, team, rec, findings) as states:
        team.save_wo(rec)
    return findings, states
