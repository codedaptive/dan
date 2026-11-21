"""project_dirs: the folders of Claude Code's projects folder."""
from pathlib import Path


def project_dirs(projects_dir):
    """The entries of the projects folder, one folder per working directory ([] when it cannot be listed)."""
    try:
        return list(Path(projects_dir).iterdir())
    except OSError:
        return []
