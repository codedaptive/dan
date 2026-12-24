"""codeteam2's entry point: parse the command line and run one command. The usage text is the package's docstring
(dan/cli/__init__.py)."""
import sys
from pathlib import Path

from functools import partial

from codeteam2.handoff_body import handoff_body
from codeteam2.parser import parser
from dan.model.errors import HerdrError
from dan.cli.cmd_await import cmd_await
from dan.cli.cmd_compact_now import cmd_compact_now
from dan.cli.cmd_decide import cmd_decide
from dan.cli.cmd_decisions import cmd_decisions
from dan.cli.cmd_down import cmd_down
from dan.cli.cmd_drop import cmd_drop
from dan.cli.cmd_ensure_loop import cmd_ensure_loop
from dan.cli.cmd_halt import cmd_halt
from dan.cli.cmd_handoff import cmd_handoff
from dan.cli.cmd_launch import cmd_launch
from dan.cli.cmd_lists import cmd_lists
from dan.cli.cmd_milestone_status import cmd_milestone_status
from dan.cli.cmd_restart_when_safe import cmd_restart_when_safe
from dan.cli.cmd_run import cmd_run
from dan.cli.cmd_say import cmd_say
from dan.cli.cmd_sleep import cmd_sleep
from dan.cli.cmd_status import cmd_status
from dan.cli.cmd_tail import cmd_tail
from dan.cli.cmd_unhalt import cmd_unhalt
from dan.cli.cmd_up import cmd_up
from dan.cli.cmd_watch import cmd_watch
from dan.cli.for_creator import for_creator
from dan.cli.logger import logger
from dan.cli.resolve_and_route_away import resolve_and_route_away


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    if args[:1] == ["deck"]:
        from codeteam2.deck_app import main as deck
        return deck(args[1:])
    a = parser().parse_args(args)
    from dan.program.session import prepare_session_environment
    prepare_session_environment(ssh=a.cmd in {"run", "up", "launch"})
    from codeteam2.program import open_team as Team, open_runtime as Runtime
    from codeteam2.command_ports import command_ports
    tool = Path(__file__).resolve().parents[2]
    ports = command_ports(lambda: a.manifest)
    if resolve_and_route_away(ports, a, tool, args):
        return
    team = Team(a.manifest)
    rt = Runtime(team, log=logger(ports, team))
    rt.creator_sender = partial(for_creator, ports)
    handoff_body(a, sys.stdin)
    if a.cmd == "nudge":
        a.channel, a.sender, a.type, a.to, a.text = "general", "codeteam", "NOTE", a.name, a.text or ["Carry on."]
        return cmd_say(ports, team, rt, a)
    try:
        {"up": cmd_up, "run": cmd_run, "say": cmd_say, "watch": cmd_watch, "await": cmd_await,
         "handoff": cmd_handoff, "decide": cmd_decide, "decisions": cmd_decisions, "milestone-status": cmd_milestone_status,
         "launch": cmd_launch, "sleep": cmd_sleep, "restart-when-safe": cmd_restart_when_safe, "status": cmd_status, "lists": cmd_lists,
         "compact-now": cmd_compact_now, "tail": cmd_tail, "down": cmd_down, "ensure-loop": cmd_ensure_loop, "drop": cmd_drop,
         "halt": cmd_halt, "unhalt": cmd_unhalt}[a.cmd](ports, team, rt, a)
    except HerdrError as e:
        sys.exit(f"herdr: {e}")


if __name__ == "__main__":
    main()
