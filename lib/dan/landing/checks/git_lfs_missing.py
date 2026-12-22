from pathlib import Path

from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts


def git_lfs_missing(ports: LandingPorts, top: Path) -> bool:
    if ports.which("git-lfs") is not None:
        return False
    try:
        tracked = ports.proc.run(["git", "ls-files", "-z"], cwd=str(top))
        if tracked.returncode:
            return False
        attributes = ports.proc.run(
            ["git", "check-attr", "-z", "--stdin", "filter"],
            cwd=str(top),
            stdin=tracked.stdout,
        )
    except (OSError, ProcessError):
        return False
    if attributes.returncode:
        return False
    fields = attributes.stdout.split(b"\0")
    return any(fields[index] == b"lfs" for index in range(2, len(fields), 3))
