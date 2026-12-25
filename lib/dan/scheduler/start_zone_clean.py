"""Start land's zone-clean in the lane's folder without waiting for make."""
from pathlib import Path

from dan.paths.env_name import env_name


def start_zone_clean(ports, folder: Path, home: Path) -> bool:
    if not ports.files.is_dir(folder):
        return False
    env = dict(ports.child_env(), MAKEFILES=str(home / "zone" / "zone.mk"))
    env[env_name("CODETEAM_HOME")] = str(home)
    env[env_name("ZONE_CLEAN_NO_WAIT")] = "1"
    ports.proc.spawn_detached(["make", "--no-print-directory", "zone-clean"], cwd=str(folder), env=env)
    return True
