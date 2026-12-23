from argparse import Namespace

from dan.model.decision_line import DecisionLine
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.cli import CommandPorts
from dan.team.team import Team


def cmd_decisions(ports: CommandPorts, team: Team, rt: object, a: Namespace) -> None:
    try:
        decisions = team.memory.decisions(" ".join(a.words), a.replaced)
    except TeamMemoryError as error:
        raise SystemExit(f"codeteam2 decisions: {error}") from error
    if not decisions:
        ports.out("No decisions.")
    for decision in decisions:
        ports.out(DecisionLine.format(decision))
