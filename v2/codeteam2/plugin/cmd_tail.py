import time

from .ct2 import ct2
from .focused_team import focused_team


def cmd_tail(_):
    mf = focused_team()
    if not mf:
        print("No codeteam team for this workspace.")
        time.sleep(3)
        return
    try:
        ct2("tail", mf, "--lines", "30")
    except KeyboardInterrupt:
        pass
