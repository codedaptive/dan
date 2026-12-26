"""Team.sessions, bound in the class body in team/team.py."""

from dan.manifest.agent_name import agent_name
from dan.model.team import Session


def sessions(self):
    team = self.team_json()
    out = []
    by_agent = {}
    for kind, keys in (("staff", self.data.staff), ("lane", team["lanes"])):
        for key in keys:
            target = self.ports.seats.launch_target(team, key)
            agent = agent_name(self.product, key)
            if agent in by_agent:
                raise ValueError(f"agent name {agent!r} is shared by keys {by_agent[agent]!r} and {key!r}")
            by_agent[agent] = key
            out.append(Session(key, target.display, kind, agent, target.cwd))
    return out
