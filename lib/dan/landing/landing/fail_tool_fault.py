from __future__ import annotations

import json
from pathlib import Path

import dan.landing.landing.failure as landing_failure
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.land_files import LANDING_FILE
from dan.landing.positions.guard import record_positions
from dan.landing.publication.reset import reset_onto
from dan.landing.shared.commands import REFUSED, die
from dan.landing.shared.tool_fault_notice import tool_fault_notice
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def fail_tool_fault(
    ports: LandingPorts, team: Team, what: str, text: str, rec: dict, folder: Path, failures: list[str]
) -> None:
    """Refuse a recorded G7 fault before attribution. Restore the waiting landing if a rerun fault followed a reset."""
    started = ports.clock.now()
    try:
        for entry in rec.get("g7_failures") or []:
            if "fault" in entry:
                raise ToolFault(f"combined integration test step {entry['step']}: {entry['fault']}")
        fail = landing_failure.fail_batch if "batch" in rec else landing_failure.fail_landing
        fail(ports, team, rec, folder, failures)
    except ToolFault as fault:
        path = team.dir / LANDING_FILE
        waiting = json.loads(text)
        if not is_file(path, ports=ports):
            position = reset_onto(ports, team, folder, waiting["position"])
            record_positions(ports, team, {f"refs/heads/{team.integration}": position}, "land-verdict")
            ports.files.write(path, text)
        tool_fault_notice(
            ports, team, waiting["position"], str(fault), tool="combined integration tests rerun",
            program="codeteam-land", folder=str(folder), minutes_lost=(ports.clock.now() - started) / 60,
        )
        die(
            ports,
            f"{what} fail: combined integration tests rerun tool fault: {fault}; "
            "the landing still waits for a verdict",
            REFUSED,
        )
