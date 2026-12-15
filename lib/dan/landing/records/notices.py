from __future__ import annotations

import re

from dan.landing.folders.guards import integration_builder
from dan.manifest.reader import runs_ccjin
from dan.landing.shared.commands import die
from dan.manifest.landing import jin2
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
    """The receipt field a new finding's row carries (SPEC-tatertot-stage5 §5.3), only on a team that runs ccjin
    (runs_ccjin): {"receipt": a.receipt} (a receipt id, none when no run shows the fault, or None when --receipt was
    not given); a code-wrong finding (`Reason: code-wrong` in a.what) with no --receipt is refused, exit 5. Any other
    team: {}, so its row is as before. An in-process caller's namespace without a receipt attribute counts as not
    given."""
    if not runs_ccjin(team):
        return {}
    receipt = getattr(a, "receipt", None)
    if jin2(team.m):
        return {"result_id": receipt} if receipt and receipt != "none" else {}
    if receipt is None and re.search(r"Reason:\s*code-wrong\b", a.what or ""):
        die(ports, "finding: a Reason: code-wrong finding needs --receipt <id> (the receipt that shows the fault) or "
                 "--receipt none (no run shows it)")
    return {"receipt": receipt}
