"""Team.session, bound in the class body in team/team.py."""


def session(self, name):
    """By key, display name or agent name."""
    for s in self.sessions():
        if s.answers(name):
            return s
    return None
