"""Team.is_user, bound in the class body in team/team.py."""


def is_user(self, to):
    return (to or "").strip().lower().replace(" ", "-") in self.USER_NAMES
