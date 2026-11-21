"""Team.team_json, bound in the class body in team/team.py."""
from .load_v1 import v1


def team_json(self):
    return v1.load_team(self.t)
