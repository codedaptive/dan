from dan.failures.raise_repeated_fault import raise_repeated_fault
from dan.failures.tool_owner import tool_owner
from dan.manifest.seats import seat_name
from dan.model.fault_record import FaultRecord
from dan.model.worktree_team import worktree_team
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def fault_notice(ports: LandingPorts, team: LandingTeam, record: FaultRecord | None) -> None:
    if record is None:
        return

    def send(to: str, text: str) -> None:
        team.notify(to, "NOTE", f"{text}; owner {tool_owner(record.tool) or 'Dan'}")

    raise_repeated_fault(ports.files, ports.clock, fault_log_path(ports.home), record.reason,
                         seat_name(team.m, "orchestrator"), send, tool=record.tool,
                         team=worktree_team(team.repo))
