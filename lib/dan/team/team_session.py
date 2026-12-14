"""Team.session, bound in the class body in team/team.py."""


def session(self, name):
    """By key, display name or agent name."""
    for s in self.sessions():
        if name in (s.key, s.display, s.agent) or name.lower() == s.display.lower():
            return s
    return None
