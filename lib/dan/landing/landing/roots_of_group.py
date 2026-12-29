from pathlib import Path

from dan.landing.landing.cargo_package import cargo_package
from dan.landing.landing.step_folders import step_folders
from dan.ports.landing import LandingPorts


def roots_of_group(ports: LandingPorts, tree: str | Path, roots: list[str], group: str, kinds: bool) -> list[str]:
    kept = [root for root in roots if step_folders(ports, tree, [root], group, kinds)]
    names = {root.strip("/") for root in kept}
    return [root for root in kept if cargo_package(Path(tree), root.strip("/"), ports=ports) not in names]
