from pathlib import Path

from dan.zone.guard_file import GUARD_FILE


def guard_paths(root, *, ports) -> Path:
    return Path(ports.git.git_dir(str(root))) / GUARD_FILE
