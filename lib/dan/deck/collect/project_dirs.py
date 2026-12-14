"""project_dirs: the folders of Claude Code's projects folder."""
from pathlib import Path


def project_dirs(ports, projects_dir):
    """The entries of the projects folder, one folder per working directory ([] when it cannot be listed)."""
    try:
        return [Path(projects_dir) / name for name in ports.files.list_folder(projects_dir)]
    except OSError:
        return []
