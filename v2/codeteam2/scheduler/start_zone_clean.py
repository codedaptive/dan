"""start_zone_clean: land's `make zone-clean` in a folder, started and left running."""
import os
import subprocess
from pathlib import Path


def start_zone_clean(folder: Path, home: Path) -> bool:
    """Starts `make --no-print-directory zone-clean` in folder with home's zone.mk (the env and cwd codeteam2 halt
    uses), detached in its own session so the loop's tick never waits for it; False, with nothing run, when folder
    does not exist."""
    if not folder.is_dir():
        return False
    subprocess.Popen(["make", "--no-print-directory", "zone-clean"], cwd=folder,
                     env=dict(os.environ, MAKEFILES=str(home / "zone" / "zone.mk"), CODETEAM_HOME=str(home)),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    return True
