from dan.failures.append_fault import append_fault
from dan.landing.records.lines import append_row, read_rows
from dan.landing.shared.commands import now
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def tool_fault_notice(
    ports: LandingPorts, team: LandingTeam, commit: str, reason: str, *,
    tool: str, program: str, folder: str, minutes_lost: float,
) -> None:
    path = team.dir / "validation-tool-faults.jsonl"
    rows = read_rows(ports.files, path, missing_ok=True)
    if any(row["commit"] == commit and row["reason"] == reason for row in rows):
        return
    append_fault(
        ports.files, ports.clock, fault_log_path(ports.files.expanduser("~", strict=True)),
        tool=program, version="unknown", reason=reason, folder=folder, minutes_lost=minutes_lost,
    )
    team.notify(
        "creator", "NOTE", f"codeteam {team.manifest.stem}: tool fault at {commit[:10]}: {tool} cannot run: {reason}"
    )
    append_row(ports.files, path, {"time": now(ports), "commit": commit, "reason": reason})
