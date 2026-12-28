from argparse import Namespace

from dan.model.milestone_status import MilestoneStatus
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.cli import CommandPorts
from dan.team.team import Team
from dan.timefmt.stamp import Stamp, stamp

from .memory_access_check import memory_access_check
from .memory_caller import memory_caller
from .report_retire_outcomes import report_retire_outcomes
from .scoped_memory import scoped_memory


def cmd_milestone_status(ports: CommandPorts, team: Team, rt: object, a: Namespace) -> None:
    caller = memory_caller(ports, team, "milestone-status")
    memory_access_check(ports, "milestone-status", "milestone_status", "read-write" if a.text else "read", scope=a.scope)
    memory = scoped_memory(team, a.scope)
    try:
        if a.text:
            outcomes = memory.set_milestone_status(MilestoneStatus(
                stamp(ports.clock.now(), Stamp.DATE), caller, " ".join(a.text)))
        else:
            status = memory.milestone_status()
    except TeamMemoryError as error:
        raise SystemExit(f"codeteam2 milestone-status: {error}") from error
    if a.text:
        report_retire_outcomes(ports, outcomes)
        return
    ports.out(f"{status.date}{' | ' + status.who if status.who else ''}\n{status.text}" if status else "No milestone status.")
