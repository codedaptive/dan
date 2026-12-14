"""Team.held, bound in the class body in team/team.py."""


def held(self, key):
    """A session the user put on hold (v1's team/held/<name>, 2026-10-24): never started by the
    loop and never prompted; its mail waits."""
    return self.ports.files.exists(self.home / "held" / key)
