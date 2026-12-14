import subprocess
import sys
import time

from .constants import V2_DIR
from .focused_team import focused_team


def cmd_questions(_):
    mf = focused_team()
    if not mf:
        print("No codeteam team for this workspace.")
        time.sleep(3)
        return
    sys.path.insert(0, str(V2_DIR))
    from codeteam2.program import open_team as Team
    q = Team(mf).t.home / "questions.md"
    if not q.exists():
        print(f"No open questions ({q} does not exist).")
        input("Enter closes.")
        return
    subprocess.run(["less", "-R", str(q)])
