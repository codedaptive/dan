from __future__ import annotations

import sys
from pathlib import Path

from dan.landing.shared.commands import now
from dan.landing.shared.findings import hold_security_findings, security_findings
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def save_joined(ports: LandingPorts, team: Team, rec: dict) -> tuple[list[dict], list[str]]:
    """Save the record as joined, holding the folder's security findings unless an earlier join held them; a save that
    raises takes them back. Returns the findings held and the hold's sentence on each. Findings that cannot be read are
    one stderr line and leave the record without "findings_held", so the folder's removal reads them again."""
    rec["joined"] = now(ports)
    findings = []
    if "findings_held" not in rec:
        try:
            findings = security_findings(ports, Path(rec["tree"]))
            rec["findings_held"] = now(ports)
        except Exception as error:
            print(f"{rec['wo']}: joined, but its security findings cannot be read: {error}; its removal reads them again",
                  file=sys.stderr)
    with hold_security_findings(ports, team, rec, findings) as states:
        team.save_wo(rec)
    return findings, states
