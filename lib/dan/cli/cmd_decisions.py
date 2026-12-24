from argparse import Namespace

from dan.model.decision_line import DecisionLine
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.cli import CommandPorts
from dan.team.team import Team

from .memory_access_check import memory_access_check
from .scoped_memory import scoped_memory


def cmd_decisions(ports: CommandPorts, team: Team, rt: object, a: Namespace) -> None:
    memory_access_check(ports, "decisions", "decision", "read", scope=a.scope)
    memory = scoped_memory(team, a.scope)
    try:
        decisions = memory.decisions(" ".join(a.words), a.replaced)
    except TeamMemoryError as error:
        raise SystemExit(f"codeteam2 decisions: {error}") from error
    if not decisions:
        ports.out("No decisions.")
    for decision in decisions:
        ports.out(DecisionLine.format(decision))
