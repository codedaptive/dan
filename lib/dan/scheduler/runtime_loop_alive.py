"""Runtime.loop_alive: whether a loop holds this team's run lock."""


def loop_alive(self):
    """True when a loop holds this team's lock (the heartbeat alone misleads right after a restart)."""
    token = self.files.lock(self.team.dir / "run.lock", timeout=0, mode=0o666)
    if token is None:
        return True
    self.files.unlock(token)
    return False
