from argparse import Namespace

from dan.model.milestone_status import MilestoneStatus
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.cli import CommandPorts
from dan.team.team import Team
from dan.timefmt.stamp import Stamp, stamp

from .memory_caller import memory_caller


def cmd_milestone_status(ports: CommandPorts, team: Team, rt: object, a: Namespace) -> None:
    try:
        if a.text:
            team.memory.set_milestone_status(MilestoneStatus(
                stamp(ports.clock.now(), Stamp.DATE), memory_caller(ports, team, "milestone-status") or "Bob",
                " ".join(a.text)))
            return
        status = team.memory.milestone_status()
    except TeamMemoryError as error:
        raise SystemExit(f"codeteam2 milestone-status: {error}") from error
    ports.out(f"{status.date} | {status.who}\n{status.text}" if status else "No milestone status.")
