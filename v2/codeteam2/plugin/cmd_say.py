import sys
import time

from dan.manifest.seats import loop_seat_name as seat_name
from .constants import V2_DIR
from .ct2 import ct2
from .focused_team import focused_team


def cmd_say(_):
    """Send the team a message from Bob: who to, what kind, what."""
    mf = focused_team()
    if not mf:
        print("No codeteam team for this workspace.")
        time.sleep(3)
        return
    sys.path.insert(0, str(V2_DIR))
    from codeteam2.program import open_team as Team
    team = Team(mf)
    names = [s.display for s in team.sessions()]
    print(f"Message to team {team.product}. Sessions: {', '.join(names)}")
    to = input("To (Enter: the orchestrator): ").strip() or seat_name(team.t.m, "orchestrator")
    kind = (input("Type [REQUEST]: ").strip() or "REQUEST").upper()
    text = input("Message: ").strip()
    if not text:
        print("Nothing sent.")
        time.sleep(1.5)
        return
    ct2("say", mf, "general", "Bob", kind, to, text)
    input("Sent. Enter closes.")
