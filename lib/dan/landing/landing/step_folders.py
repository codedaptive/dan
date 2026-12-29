from pathlib import Path

from dan.landing.landing.cargo_package import cargo_package
from dan.ports.landing import LandingPorts


def _root_steps(zone_tool, tree: Path, root: str, group: str, kinds: bool) -> tuple[list[str], list[str]]:
    legs, _, whole, _ = zone_tool.root_plan(tree / root, root, group, kinds)
    paths = [leg[1] for leg in legs if leg[0] != "cargo"]
    if whole:
        return [root], paths
    real_root = zone_tool.real_rel(tree / root, root)[1] if legs else root
    return [path for path in paths if path != real_root], []


def step_folders(ports: LandingPorts, tree: str | Path, roots: list[str], group: str, kinds: bool, *,
                 memo: dict[Path, str | None] | None = None) -> list[str]:
    zone_tool, tree, memo = ports.zone_tool(), Path(tree), {} if memo is None else memo
    real_rel, steps, taken, nested = zone_tool.real_rel, [], set(), {}
    for root in (root.strip("/") for root in roots):
        found, covered = _root_steps(zone_tool, tree, root, group, kinds)
        if package := cargo_package(tree, root, ports=ports, memo=memo):
            found = [root]
            nested[real_rel(tree / root, root)[1]] = real_rel(tree / package, package)[1]
        steps += [path for path in dict.fromkeys(real_rel(tree / p, p)[1] for p in found) if path not in taken]
        taken.update(steps, (real_rel(tree / p, p)[1] for p in covered))
    return [step for step in steps if nested.get(step) not in steps]
