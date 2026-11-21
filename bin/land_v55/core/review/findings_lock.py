# findings_lock: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

class FindingsLock:
    def __init__(self, team):
        (team.dir / "findings").mkdir(exist_ok=True)
        self.p = team.dir / "findings" / ".lock"

    def __enter__(self):
        self.fd = os.open(self.p, os.O_RDWR | os.O_CREAT, 0o644)
        fcntl.flock(self.fd, fcntl.LOCK_EX)

    def __exit__(self, *a):
        os.close(self.fd)
