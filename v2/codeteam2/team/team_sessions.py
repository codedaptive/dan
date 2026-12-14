"""Team.sessions, bound in the class body in team/team.py."""
from pathlib import Path

from .agent_name import agent_name
from .load_v1 import v1
from dan.model.team import Session


def sessions(self):
    team = self.team_json()
    out = []
    for key in self.t.staff():
        cwd, display, *_ = v1.launch_target(self.t, team, key)
        out.append(Session(key, display, "staff", agent_name(self.product, key), Path(cwd)))
    for key in team["lanes"]:
        cwd, display, *_ = v1.launch_target(self.t, team, key)
        out.append(Session(key, display, "lane", agent_name(self.product, key), Path(cwd)))
    return out
