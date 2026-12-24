from collections.abc import Callable
from pathlib import Path

from dan.ports.landing import LandingPorts


def unscoped_answer(ports: LandingPorts, tree: Path | str, path: str, base: str | None, docs: tuple[str, ...],
                    owners: Callable[[str], set[str]]) -> tuple[set[str] | None, str | None]:
    zones = ports.unscoped_reach(tree, path, base, docs, owners)
    return (None, "unknown") if zones is None else (zones, None)
