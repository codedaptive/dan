from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.failures.read_faults import read_faults
from dan.landing.checks.copy_unplaced import copy_unplaced
from dan.landing.landing.membership import landing_members
from dan.landing.shared.fault_notice import fault_notice
from dan.model.fault_record import FaultRecord
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def unplaced_request(ports: LandingPorts, team: Team, folder: Path, rec: dict,
                     unplaced: list[tuple[str, str]]) -> None:
    entries = [
        {"squash": member["change_id"], "file": path, "cause": cause}
        for member in landing_members(rec)
        for path, cause in unplaced if path in member["changed"]
    ]
    if rec.get("unplaced") == entries:
        return
    copy_unplaced({"unplaced": entries}, rec)
    faults = [entry for entry in entries if not entry["cause"].startswith("unplaced-table")]
    if faults:
        _log_unreadable(ports, team, str(folder), _reason(faults))
    batch = entries[0]["squash"]
    team.notify(team.c("orchestrator", "orc"), "REQUEST",
                f'{_reason(entries)}. Answer with codeteam-land <manifest> reach-answer {batch} <kit>... '
                f'or reach-answer {batch} none --reason "<why>".')


def _reason(entries):
    return "G7 unplaced: " + "; ".join(
        f"{entry['squash']} {entry['file']} (cause: {entry['cause']})" for entry in entries
    )


def _log_unreadable(ports: LandingPorts, team: Team, folder: str, reason: str) -> None:
    path = fault_log_path(ports.home)
    fault = FaultRecord(ports.clock.now(), "ccdan", "unknown", reason, folder, 0)
    stored = parse_fault_line(format_fault_line(fault))
    for prior in read_faults(ports.files, path, 0, float("inf")):
        if stored is not None and prior.reason == stored.reason and prior.folder == stored.folder:
            return
    record = append_fault(ports.files, ports.clock, path, tool=fault.tool, version=fault.version,
                          reason=reason, folder=folder, minutes_lost=fault.minutes_lost)
    fault_notice(ports, team, record)
