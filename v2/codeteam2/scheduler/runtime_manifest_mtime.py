"""Runtime.manifest_mtime: when the team's manifest last changed."""
import os


def manifest_mtime(self):
    try:
        return os.path.getmtime(self.team.manifest)
    except (OSError, AttributeError, TypeError):
        return None
