from pathlib import Path

from dan.ports.landing import LandingPorts


def folder_present(ports: LandingPorts, tree: Path) -> bool:
    return ports.files.exists(tree) or ports.files.is_link(tree)
