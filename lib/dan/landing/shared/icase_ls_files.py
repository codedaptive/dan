from pathlib import Path

from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts


def icase_ls_files(ports: LandingPorts, tree: Path, name: str) -> list[str] | None:
    listed = git(ports, tree, "ls-files", "-z", "--", f":(icase){name}", check=False)
    return None if listed.returncode else [path for path in listed.stdout.split("\0") if path]
