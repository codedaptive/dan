import argparse

from dan import cli
from dan.cli.cmd_say import TYPES


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="codeteam2", description=cli.__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def p(name, description=None):
        sp = sub.add_parser(name, description=description)
        sp.add_argument("manifest", help="the team's manifest file" if description else None)
        return sp
    sp = p("up", "Bring the team up: its hc core, the roles, the staff sessions (one start at a time) "
                 "and the loop.")
    sp.add_argument("targets", nargs="*",
                    help="the sessions to start; none named starts every staff session that is not held "
                         "(none with --loop-only or while the team is halted)")
    sp.add_argument("--no-loop", action="store_true", help="start no loop: up neither starts nor checks it")
    sp.add_argument("--resume", action="store_true", help="resume the staff sessions codeteam2 last ran")
    sp.add_argument("--loop-only", action="store_true",
                    help="start no session now: the loop starts each one when mail comes for it")
    sp.add_argument("--if-was-up", action="store_true",
                    help="only if the team was up, not down and not halted: the reboot return "
                         "(up --if-was-up --resume)")
    sp = p("run"); sp.add_argument("--once", action="store_true")
    sp = p("say", "Send a message to one or more sessions on a channel.")
    sp.add_argument("channel", help="the channel: a team channel such as general, link:<team> for another team, "
                                    "or an external assistant's name")
    sp.add_argument("sender", help="who sends it: in a session, that session, or codeteam for tools")
    sp.add_argument("type", help="the message type: " + ", ".join(TYPES))
    sp.add_argument("to", help="for a Director's REPORT on reports, a new local filename.md; otherwise the "
                                 "session it is for, several with commas; all, from the orchestrator, is "
                                 "queued for every other session without waking one, and from anyone else goes "
                                 "to the orchestrator alone")
    sp.add_argument("text", nargs="+", help="the message")
    sp.add_argument("--no-wake", action="store_true",
                    help="never start the target: this team's running session gets it now, a sleeping one holds it "
                         "until it runs; another team's, and link: to a team or one of its assistants, is passed on to its say; external "
                         "assistants' channels and an assistant's own links are refused")
    sp = p("handoff", "Write your handoff from stdin or read a seat's latest handoff.")
    sp.add_argument("--read", nargs="?", const="", default=None, metavar="SEAT", help="default: your seat")
    scope = dict(choices=("repo", "central"), default="repo",
                 help="repo (default) or central, the machine's shared store")
    sp = p("decide", "Record a decision for a subject, replacing its previous decision.")
    sp.add_argument("subject")
    sp.add_argument("text", nargs="+")
    sp.add_argument("--by", metavar="WHO")
    sp.add_argument("--scope", **scope)
    sp = p("decisions", "List current decisions matching the given words.")
    sp.add_argument("words", nargs="*")
    sp.add_argument("--replaced", action="store_true", help="include replaced decisions")
    sp.add_argument("--scope", **scope)
    sp = p("milestone-status", "Show the current milestone status or set it to the given text.")
    sp.add_argument("--scope", **scope)
    sp.add_argument("text", nargs="*")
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
                    help="also remove the team's finished terminals; a terminal still running is named, not removed")
    sp = p("halt", "Halt the team and keep it down. Any seat still live after --wait seconds is killed.")
    sp.add_argument("--wait", type=int, default=180,
                    help="seconds to wait before killing any remaining seats")
    sp.add_argument("--grace", type=int, default=60,
                    help="seconds before a seat still working is interrupted and sent /exit again")
    sp.add_argument("--reason", default="")
    sp = p("unhalt"); sp.add_argument("targets", nargs="*")
    p("ensure-loop", "Start the team's hc core and the loop if the team is up and they are not.")
    sp = p("drop"); sp.add_argument("ids", nargs="+"); sp.add_argument("--note", default="")
    return ap
