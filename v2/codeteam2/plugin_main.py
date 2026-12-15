from functools import partial

from dan import plugin
from dan.plugin.cmd_board import cmd_board
from dan.plugin.cmd_open import cmd_open
from dan.plugin.cmd_questions import cmd_questions
from dan.plugin.cmd_say import cmd_say
from dan.plugin.cmd_sleep import cmd_sleep
from dan.plugin.cmd_startup import cmd_startup
from dan.plugin.cmd_tail import cmd_tail
from dan.plugin.cmd_wake import cmd_wake
from dan.plugin.ct2 import ct2
from dan.team.wake_run import wake_run


COMMANDS = {"startup": cmd_startup, "open": cmd_open, "board": cmd_board, "tail": cmd_tail, "say": cmd_say,
            "questions": cmd_questions, "wake": cmd_wake, "sleep": cmd_sleep,
            "wake-run": lambda ports, a: wake_run(partial(ct2, ports), ports.panes.notify, a)}


def main(argv: list[str], ports=None) -> int | None:
    import argparse
    ap = argparse.ArgumentParser(prog="codeteam2 plugin", description=plugin.__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=sorted(COMMANDS))
    ap.add_argument("rest", nargs="*")
    a = ap.parse_args(argv)
    if ports is None:
        from .plugin_ports import plugin_ports
        ports = plugin_ports(a.cmd)
    return COMMANDS[a.cmd](ports, a)
