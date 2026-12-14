from dan.team.wake_run import wake_run

from .. import plugin as _pkg
from .cmd_board import cmd_board
from .cmd_open import cmd_open
from .cmd_questions import cmd_questions
from .cmd_say import cmd_say
from .cmd_sleep import cmd_sleep
from .cmd_startup import cmd_startup
from .cmd_tail import cmd_tail
from .cmd_wake import cmd_wake

COMMANDS = {"startup": cmd_startup, "open": cmd_open, "board": cmd_board, "tail": cmd_tail, "say": cmd_say,
            "questions": cmd_questions, "wake": cmd_wake, "sleep": cmd_sleep,
            "wake-run": lambda a: wake_run(_pkg.ct2, _pkg.notify, a)}


def main(argv: list[str]) -> int | None:
    import argparse
    ap = argparse.ArgumentParser(prog="codeteam2 plugin", description=_pkg.__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=sorted(COMMANDS))
    ap.add_argument("rest", nargs="*")
    a = ap.parse_args(argv)
    return COMMANDS[a.cmd](a)
