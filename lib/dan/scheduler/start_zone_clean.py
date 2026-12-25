"""Start land's zone-clean in the lane's folder without waiting for make."""
from pathlib import Path

from dan.paths.zone_clean_argv import zone_clean_argv


def start_zone_clean(ports, folder: Path, home: Path) -> bool:
    if not ports.files.is_dir(folder):
        return False
    env = dict(ports.child_env(), CODETEAM_HOME=str(home))
    ports.proc.spawn_detached(zone_clean_argv(folder, home), cwd=str(folder), env=env)
    return True
