"""Team.state_path, bound in the class body in team/team.py."""


def state_path(self):
    return self.dir / "state.json"
