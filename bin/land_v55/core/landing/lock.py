# lock: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

class Lock:
    """The team's landing lock, for one `with` block: the block's end unlocks and closes the file (D500)."""
    def __init__(self, team):
        self.f = open(team.dir / "lock", "w")

    def __enter__(self):
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        try:
            fcntl.flock(self.f, fcntl.LOCK_UN)
        finally:
            self.f.close()
