from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from dan.landing.landing.checks import zone_tests
from dan.landing.landing.roots import lane_rec, test_folders
from dan.landing.queue.units import root_run_step, unit_plan
from dan.paths.moves import folder_kind
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.testsel.kinds import kinds_by_name


def zone_integration_steps(
    ports: LandingPorts, team: Team, tree: str | Path, zone: str, cls: str, group: str = "integration",
    files: Iterable[str] = (), base: str | None = None,
) -> list[tuple[str, str]]:
    """A named zone's integration steps: one root run when a by-name lane owns tests outside its test folders,
    else zone_tests' steps."""
    if kinds_by_name(getattr(team, "m", {}).get("env", {})) and not lane_rec(team, zone).get("test"):
        plan = unit_plan("integration", ports=ports)
        if ports.loose_owned_tests(Path(tree), team.zones.get(zone, []),
                                   test_folders(ports, team, tree, zone, "integration"),
                                   lambda path, rel: folder_kind(rel) not in ("unit", "validation")
                                   and plan(path, rel)):
            return [root_run_step(team, zone, cls, ports=ports)]
    return zone_tests(ports, team, tree, zone, cls, group=group, files=files, base=base)
