from .cmd_up import cmd_up


def cmd_unhalt(team, rt, a):
    """Bring a halted team back: remove team/HALTED and start its standing sessions where they left off
    (codeteam2 up --resume). Lanes start as mail reaches them."""
    from types import SimpleNamespace
    (team.t.home / "HALTED").unlink(missing_ok=True)
    print(f"{team.product}: unhalted")
    cmd_up(team, rt, SimpleNamespace(if_was_up=False, loop_only=False, targets=a.targets, resume=True, no_loop=False))
