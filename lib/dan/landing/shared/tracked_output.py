from pathlib import Path

from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts


def tracked_output(ports: LandingPorts, tree: Path, name: str) -> bool:
    """Whether the folder name in tree must be kept as source: git tracks a file in it, or git cannot say."""
    listed = git(ports, tree, "ls-files", "--", name, check=False)
    return bool(listed.returncode or listed.stdout)
