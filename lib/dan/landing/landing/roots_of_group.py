from pathlib import Path

from dan.landing.landing.cargo_package import cargo_package
from dan.landing.landing.step_folders import step_folders
from dan.ports.landing import LandingPorts


def roots_of_group(ports: LandingPorts, tree: str | Path, roots: list[str], group: str, kinds: bool, *,
                   memo: dict[Path, str | None] | None = None) -> list[str]:
    memo = {} if memo is None else memo
    kept = [root for root in roots if step_folders(ports, tree, [root], group, kinds, memo=memo)]
    names = {root.strip("/") for root in kept}
    return [root for root in kept
            if cargo_package(Path(tree), root.strip("/"), ports=ports, memo=memo) not in names]
