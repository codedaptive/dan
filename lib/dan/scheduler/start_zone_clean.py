"""Start land's zone-clean in the lane's folder without waiting for make."""
from pathlib import Path

from dan.paths.clean_make_env import clean_make_env
from dan.paths.zone_clean_argv import zone_clean_argv


def start_zone_clean(ports, folder: Path, home: Path) -> bool:
    if not ports.files.is_dir(folder):
        return False
    env = clean_make_env(ports.child_env())
    ports.proc.spawn_detached(zone_clean_argv(folder, home), cwd=str(folder), env=env)
    return True
