from __future__ import annotations

from pathlib import Path

from dan.landing.shared.commands import git
from dan.model.errors import JjError, ProcessError
from dan.ports.landing import LandingPorts


def set_zit_folder_head(ports: LandingPorts, folder: Path, zone: str, *, attached: bool) -> None:
    """Put the zone folder's HEAD on zone/<zone> (attached), or detach it at the commit it is on, leaving the index and
    files as they are. While it is detached git lists no folder on the zone's branch, so a join that moves the branch
    leaves the tree under test alone. A git call that fails or cannot start raises JjError. The caller holds the zone's
    ZIT lock and, inside it, its change lock."""
    args = ("symbolic-ref", "HEAD", f"refs/heads/zone/{zone}") if attached else ("checkout", "-q", "--detach")
    try:
        result = git(ports, folder, *args, check=False)
    except (OSError, ValueError, ProcessError) as error:
        raise JjError(f"git {' '.join(args)} failed in {folder}: {error}") from error
    if result.returncode:
        raise JjError(f"git {' '.join(args)} failed in {folder}: {(result.stdout + result.stderr).strip()}")
