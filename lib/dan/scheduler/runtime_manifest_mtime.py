"""Runtime.manifest_mtime: when the team's manifest last changed."""


def manifest_mtime(self):
    try:
        return self.files.info(self.team.manifest).mtime
    except (OSError, AttributeError, TypeError):
        return None
