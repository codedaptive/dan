from dan.landing.records.lines import append_row, read_rows
from dan.landing.shared.append_tool_fault import append_tool_fault
from dan.landing.shared.commands import now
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
    append_tool_fault(ports, tool=program, reason=reason, folder=folder, minutes_lost=minutes_lost)
    team.notify(
        "creator", "NOTE", f"codeteam {team.manifest.stem}: tool fault at {commit[:10]}: {tool} cannot run: {reason}"
    )
    append_row(ports.files, path, {"time": now(ports), "commit": commit, "reason": reason})
