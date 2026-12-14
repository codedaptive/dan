from .ct2 import ct2
from .focused_team import focused_team


def cmd_tail(ports, _):
    mf = focused_team(ports)
    if not mf:
        ports.out("No codeteam team for this workspace.")
        ports.clock.sleep(3)
        return
    try:
        ct2(ports, "tail", mf, "--lines", "30")
    except KeyboardInterrupt:
        pass
