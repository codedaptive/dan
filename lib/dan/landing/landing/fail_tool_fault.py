from __future__ import annotations

import json
from pathlib import Path

import dan.landing.landing.failure as landing_failure
import dan.landing.landing.membership as landing_membership
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.land_files import LANDING_FILE
from dan.landing.positions.guard import record_positions
from dan.landing.publication.reset import reset_onto
from dan.landing.records.record_failure import record_failure
from dan.landing.shared.commands import REFUSED, die
from dan.landing.validation.tool_fault_notice import tool_fault_notice
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def fail_tool_fault(
    ports: LandingPorts, team: Team, what: str, text: str, rec: dict, folder: Path, failures: list[str]
) -> None:
    """A fail verdict (fail_batch, or fail_landing for one squash). A G7 rerun tool fault on the way puts the landing
    back as it was read from `text` when it no longer waits (integration reset onto its position, recorded under
    land-verdict), tells creator once per position and fault (tool_fault_notice) and exits 5."""
    fail = landing_failure.fail_batch if "batch" in rec else landing_failure.fail_landing
    try:
        fail(ports, team, rec, folder, failures)
    except ToolFault as fault:
        path = team.dir / LANDING_FILE
        waiting = json.loads(text)
        if not is_file(path, ports=ports):
            position = reset_onto(ports, team, folder, waiting["position"])
            record_positions(ports, team, {f"refs/heads/{team.integration}": position}, "land-verdict")
            ports.files.write(path, text)
        tool_fault_notice(ports, team, waiting["position"], str(fault), tool="G7 rerun")
        reason = f"{what} fail: G7 rerun tool fault: {fault}; the landing still waits for a verdict"
        members = landing_membership.landing_members(waiting)
        record_failure(ports, team, members, "combined-tests", reason, [str(fault)], report_fault=False)
        die(ports, reason, REFUSED)
