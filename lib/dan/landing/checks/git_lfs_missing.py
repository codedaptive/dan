from pathlib import Path

from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts


def git_lfs_missing(ports: LandingPorts, top: Path) -> bool:
    try:
        if ports.which("git-lfs") is not None:
            return False
        tracked = ports.proc.run(["git", "ls-files", "-z", ":(attr:filter=lfs)"], cwd=str(top))
    except (OSError, ProcessError):
        return False
    return tracked.returncode == 0 and bool(tracked.stdout)
