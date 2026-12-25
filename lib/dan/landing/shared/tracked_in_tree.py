from pathlib import Path

from dan.landing.shared.commands import git
from dan.paths.tracked_output import tracked_output
from dan.ports.landing import LandingPorts


def tracked_in_tree(ports: LandingPorts, tree: Path, name: str) -> bool:
    return tracked_output(name, lambda folder: _icase_ls_files(ports, tree, folder))


def _icase_ls_files(ports: LandingPorts, tree: Path, name: str) -> list[str] | None:
    listed = git(ports, tree, "ls-files", "-z", "--", f":(icase){name}", check=False)
    return None if listed.returncode else [path for path in listed.stdout.split("\0") if path]
