"""Runtime.loop_alive: whether a loop holds this team's run lock."""
import fcntl


def loop_alive(self):
    """True when a loop holds this team's lock (the heartbeat alone misleads right after a restart)."""
    try:
        with open(self.team.dir / "run.lock", "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(f, fcntl.LOCK_UN)
            return False
    except BlockingIOError:
        return True
