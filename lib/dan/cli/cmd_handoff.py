from argparse import Namespace

from dan.model.handoff import Handoff
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.cli import CommandPorts
from dan.team.team import Team
from dan.timefmt.stamp import Stamp, stamp

from .memory_access_check import memory_access_check
from .memory_caller import memory_caller


def cmd_handoff(ports: CommandPorts, team: Team, rt: object, a: Namespace) -> None:
    caller = memory_caller(ports, team, "handoff")
    try:
        if a.read is None:
            memory_access_check(ports, "handoff", "handoff", "read-write")
            team.memory.write_handoff(Handoff(caller, stamp(ports.clock.now(), Stamp.DATE), a.text))
            return
        if caller is None:
            memory_access_check(ports, "handoff", "handoff", "read")
        key = a.read or caller
        seat = team.session(key)
        if seat is None:
            raise SystemExit(f"codeteam2 handoff: no session named {key} in team {team.manifest}.")
        if seat.key != caller:
            memory_access_check(ports, "handoff", "handoff", "read", target=seat.key)
        else:
            memory_access_check(ports, "handoff", "handoff", "read")
        handoff = team.memory.handoff(seat.key)
        if handoff is None:
            old_file = team.ports.seats.launch_target(team.team_json(), seat.key).session_dir / "ledger/reports/handoff.md"
            if not ports.files.exists(old_file):
                ports.out(f"No handoff for {seat.display}.")
                return
            handoff = Handoff(seat.key, stamp(ports.clock.now(), Stamp.DATE), ports.files.read_text(old_file))
            team.memory.write_handoff(handoff)
        ports.out(handoff.text)
    except TeamMemoryError as error:
        raise SystemExit(f"codeteam2 handoff: {error}") from error
