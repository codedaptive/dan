"""codeteam2's entry point: parse the command line and run one command. The usage text is the package's docstring
(dan/cli/__init__.py)."""
import argparse
import sys
from dataclasses import replace
from pathlib import Path

from functools import partial

from dan import cli
from dan.model.errors import HerdrError
from dan.cli.cmd_await import cmd_await
from dan.cli.cmd_compact_now import cmd_compact_now
from dan.cli.cmd_down import cmd_down
from dan.cli.cmd_drop import cmd_drop
from dan.cli.cmd_ensure_loop import cmd_ensure_loop
from dan.cli.cmd_halt import cmd_halt
from dan.cli.cmd_launch import cmd_launch
from dan.cli.cmd_lists import cmd_lists
from dan.cli.cmd_restart_when_safe import cmd_restart_when_safe
from dan.cli.cmd_run import cmd_run
from dan.cli.cmd_say import TYPES, cmd_say
from dan.cli.cmd_sleep import cmd_sleep
from dan.cli.cmd_status import cmd_status
from dan.cli.cmd_tail import cmd_tail
from dan.cli.cmd_unhalt import cmd_unhalt
from dan.cli.cmd_up import cmd_up
from dan.cli.cmd_watch import cmd_watch
from dan.cli.for_creator import for_creator
from dan.cli.logger import logger
from dan.cli.resolve_and_route_away import resolve_and_route_away
from dan.cli.retry_forwards import retry_forwards
from dan.paths.new_stored_names import NEW_STORED


def _helper(a, environ, proc):
    from codeteam2.command_ports import command_ports
    from codeteam2.helper_command import helper_command
    ports = command_ports()
    status = helper_command(replace(ports, env=ports.env if environ is None else environ, proc=proc or ports.proc),
                            a.seat, a.agent, a.prompt)
    if status and environ is None and proc is None:
        sys.exit(status)
    return status


def main(argv=None, *, environ=None, proc=None):
    args = sys.argv[1:] if argv is None else list(argv)
    if args[:1] == ["deck"]:
        from codeteam2.deck_app import main as deck
        return deck(args[1:])
    ap = argparse.ArgumentParser(prog="codeteam2", description=cli.__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def p(name, description=None):
        sp = sub.add_parser(name, description=description)
        sp.add_argument("manifest", help="the team's manifest file" if description else None)
        return sp
    sp = p("up", "Bring the team up: its herdr workspace, the roles, the staff sessions (one start at a time) "
                 "and the loop.")
    sp.add_argument("targets", nargs="*",
                    help="the sessions to start; none named starts every staff session that is not held "
                         "(none with --loop-only or while the team is halted)")
    sp.add_argument("--no-loop", action="store_true", help="start no loop: up neither starts nor checks it")
    sp.add_argument("--resume", action="store_true", help="resume the staff sessions codeteam2 last ran")
    sp.add_argument("--loop-only", action="store_true",
                    help="start no session now: the loop starts each one when mail comes for it")
    sp.add_argument("--if-was-up", action="store_true",
                    help="only if the team was up (not taken down): the plugin's autostart after a restart")
    sp = p("run"); sp.add_argument("--once", action="store_true")
    sp = p("say", "Send a message to one or more sessions on a channel.")
    sp.add_argument("channel", help="the channel: a team channel such as general, link:<team> for another team, "
                                    "or an external assistant's name")
    sp.add_argument("sender", help="who sends it: in a session, that session, or codeteam for tools")
    sp.add_argument("type", help="the message type: " + ", ".join(TYPES))
    sp.add_argument("to", help="for Director REPORT on reports, a new local filename.md. Otherwise the session "
                                 "it is for, several with commas; all, from the orchestrator, is "
                                 "queued for every other session without waking one, and from anyone else goes "
                                 "to the orchestrator alone")
    sp.add_argument("text", nargs="+", help="the message")
    sp.add_argument("--no-wake", action="store_true",
                    help="never start the target: this team's running session gets it now, a sleeping one holds it "
                         "until it runs; another team's, and link: to a team or one of its assistants, is passed on to its say; external "
                         "assistants' channels and an assistant's own links are refused")
    for name in ("watch", "await"):
        sp = p(name); sp.add_argument("name")
        if name == "await":
            sp.add_argument("feature", nargs="?", default=None)
        sp.add_argument("--now", action="store_true")
        sp.add_argument("--also", default=""); sp.add_argument("--timeout", default="")
    sp = p("launch"); sp.add_argument("targets", nargs="+"); sp.add_argument("--resume", action="store_true")
    sp.add_argument("--now", action="store_true")
    sp = p("sleep"); sp.add_argument("name"); sp.add_argument("--force", action="store_true")
    sp = p("restart-when-safe"); sp.add_argument("targets", nargs="+")
    p("status", "Show every session's real state and its mail.")
    sp = p("lists"); sp.add_argument("--milestones", action="store_true")
    sp = p("tail"); sp.add_argument("--lines", type=int, default=15)
    sp = p("compact-now"); sp.add_argument("name"); sp.add_argument("transcript", nargs="?", default="")
    sp = p("nudge"); sp.add_argument("name"); sp.add_argument("text", nargs="*")
    sp = p("down", "Ask every session to end; one that cannot stop safely is left running and named.")
    sp.add_argument("--close", action="store_true",
                    help="also remove the workspace, unless a session's owner is unknown (then it is kept)")
    sp = p("halt"); sp.add_argument("--wait", type=int, default=180); sp.add_argument("--grace", type=int, default=60)
    sp.add_argument("--reason", default="")
    sp = p("unhalt"); sp.add_argument("targets", nargs="*")
    p("ensure-loop", "Start herdr's server and the loop if the team is up and they are not.")
    sp = p("drop"); sp.add_argument("ids", nargs="+"); sp.add_argument("--note", default="")
    sp = sub.add_parser("helper", description="Start a Codex seat's helper: a Claude model runs as claude -p, "
                                              "an OpenAI model is left to spawn_agent.")
    sp.add_argument("seat", help="the Codex seat asking for the helper")
    sp.add_argument("agent", help="the agent's name: its TOML file in $CODEX_HOME/agents")
    sp.add_argument("prompt", help="the task for the helper")
    a = ap.parse_args(args)
    if a.cmd == "helper":
        return _helper(a, environ, proc)
    from dan.program.session import prepare_session_environment
    prepare_session_environment(ssh=a.cmd in {"run", "up", "launch"})
    from codeteam2.program import open_team as Team, open_runtime as Runtime
    from codeteam2.command_ports import command_ports
    tool = Path(__file__).resolve().parents[2]
    ports = command_ports()
    if resolve_and_route_away(ports, a, tool, args):
        return
    team = Team(a.manifest)
    rt = Runtime(team, log=logger(ports, team))
    rt.creator_sender = partial(for_creator, ports)
    rt.forward_retrier = partial(retry_forwards, ports)
    if a.cmd == "nudge":
        a.channel, a.sender, a.type, a.to, a.text = "general", NEW_STORED.sender, "NOTE", a.name, a.text or ["Carry on."]
        return cmd_say(ports, team, rt, a)
    try:
        {"up": cmd_up, "run": cmd_run, "say": cmd_say, "watch": cmd_watch, "await": cmd_await,
         "launch": cmd_launch, "sleep": cmd_sleep, "restart-when-safe": cmd_restart_when_safe, "status": cmd_status, "lists": cmd_lists,
         "compact-now": cmd_compact_now, "tail": cmd_tail, "down": cmd_down, "ensure-loop": cmd_ensure_loop, "drop": cmd_drop,
         "halt": cmd_halt, "unhalt": cmd_unhalt}[a.cmd](ports, team, rt, a)
    except HerdrError as e:
        sys.exit(f"herdr: {e}")


if __name__ == "__main__":
    main()
