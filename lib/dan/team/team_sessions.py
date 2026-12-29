"""Team.sessions, bound in the class body in team/team.py."""

from dan.model.team import Session
from .agent_name import agent_name
from dan.manifest.harness_of import harness_of


def sessions(self):
    team = self.team_json()
    out = []
    for kind, keys in (("staff", self.data.staff), ("lane", team["lanes"])):
        for key in keys:
            target = self.ports.seats.launch_target(team, key)
            try:
                harness = harness_of(self.data.manifest, key)
            except ValueError:
                harness = "invalid"
            out.append(Session(key, target.display, kind, agent_name(self.product, key), target.cwd,
                               harness=harness))
    return out
