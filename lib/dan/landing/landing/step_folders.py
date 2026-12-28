from pathlib import Path

from dan.ports.landing import LandingPorts


def _root_steps(zone_tool, tree: Path, root: str, group: str, kinds: bool) -> tuple[list[str], list[str]]:
    legs, _, whole, _ = zone_tool.root_plan(tree / root, root, group, kinds)
    if whole:
        return [root], [rel for _, rel in legs]
    real_root = zone_tool.real_rel(tree / root, root)[1] if legs else root
    return [rel for _, rel in legs if rel != real_root], []


def step_folders(ports: LandingPorts, tree: str | Path, roots: list[str], group: str, kinds: bool) -> list[str]:
    zone_tool, tree = ports.zone_tool(), Path(tree)
    real_rel, steps, taken = zone_tool.real_rel, [], set()
    for root in (root.strip("/") for root in roots):
        found, covered = _root_steps(zone_tool, tree, root, group, kinds)
        steps += [path for path in dict.fromkeys(real_rel(tree / p, p)[1] for p in found) if path not in taken]
        taken.update(steps, (real_rel(tree / p, p)[1] for p in covered))
    return steps
