import posixpath
from pathlib import Path

from dan.ports.landing import LandingPorts


def rebased_paths(ports: LandingPorts, paths: list[str], top: Path, at: Path) -> list[str]:
    """paths under top moved onto at; unchanged when at is top."""
    if at == top:
        return paths
    return [str(at / posixpath.relpath(ports.files.resolve(Path(p)), ports.files.resolve(top))) for p in paths]
