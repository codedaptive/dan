from .cmd_up import cmd_up


def cmd_unhalt(ports, team, rt, a):
    """Bring a halted team back: remove team/HALTED and start its standing sessions where they left off
    (codeteam2 up --resume). Lanes start as mail reaches them."""
    from types import SimpleNamespace
    ports.files.remove(team.home / "HALTED", missing_ok=True)
    ports.out(f"{team.product}: unhalted")
    cmd_up(ports, team, rt, SimpleNamespace(if_was_up=False, loop_only=False, targets=a.targets, resume=True, no_loop=False))
