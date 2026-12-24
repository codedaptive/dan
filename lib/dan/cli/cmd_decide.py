from argparse import Namespace

from dan.model.decision import Decision
from dan.model.decision_line import DecisionLine
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.cli import CommandPorts
from dan.team.team import Team
from dan.timefmt.stamp import Stamp, stamp

from .memory_access_check import memory_access_check
from .memory_caller import memory_caller
from .scoped_memory import scoped_memory


def cmd_decide(ports: CommandPorts, team: Team, rt: object, a: Namespace) -> None:
    memory_access_check(ports, "decide", "decision", "read-write", scope=a.scope)
    memory = scoped_memory(team, a.scope)
    caller = memory_caller(ports, team, "decide")
    who = a.by or caller
    decision = Decision(a.subject, stamp(ports.clock.now(), Stamp.DATE), who, " ".join(a.text))
    try:
        memory.decide(decision)
    except TeamMemoryError as error:
        raise SystemExit(f"codeteam2 decide: {error}") from error
    ports.out(DecisionLine.format(decision))
