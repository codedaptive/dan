from pathlib import Path

from dan.ports.landing import LandingPorts


def _root_steps(
    zone_tool, tree: str | Path, root: str, real, group: str, kinds: bool
) -> tuple[list[str], list[str]]:
    legs, _, whole, _ = zone_tool.root_plan(Path(tree) / root, root, group, kinds)
    if whole:
        return [root], [rel for _, rel in legs]
    real_root = real(root) if legs else root
    return [rel for _, rel in legs if rel != real_root], []


def step_folders(ports: LandingPorts, tree: str | Path, roots: list[str], group: str, kinds: bool) -> list[str]:
    zone_tool = ports.zone_tool()
    real_tree = ports.files.resolve(Path(tree))

    def real(path: str) -> str:
        resolved = ports.files.resolve(Path(tree) / path)
        return resolved.relative_to(real_tree).as_posix() if resolved.is_relative_to(real_tree) else path

    steps, taken = [], set()
    for root in (root.strip("/") for root in roots):
        found, covered = _root_steps(zone_tool, tree, root, real, group, kinds)
        steps += [path for path in dict.fromkeys(map(real, found)) if path not in taken]
        taken.update(steps, map(real, covered))
    return steps
