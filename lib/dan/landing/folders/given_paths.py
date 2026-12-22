from pathlib import PurePosixPath

from dan.landing.folders.in_commit import in_commit
from dan.landing.shared.commands import die, git
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def given_paths(ports: LandingPorts, team: LandingTeam, tree: str, wo: str, paths: list[str]) -> list[str]:
    for path in paths:
        if not path or path.startswith("/") or ".." in PurePosixPath(path).parts:
            die(ports, f"folder-widen {wo}: expected a repo-relative path, got {path!r}", 2)
    head = git(ports, tree, "rev-parse", "HEAD", check=False)
    if head.returncode:
        raise JjError(f"git rev-parse HEAD failed in {tree}: {head.stderr.strip()}")
    present = set(in_commit(ports, team, paths, head.stdout.strip()))
    absent = [path for path in paths if path not in present]
    if absent:
        die(ports, f"folder-widen {wo}: not in HEAD: {', '.join(absent)}", 2)
    return paths
