from __future__ import annotations

from collections.abc import Callable
from functools import partial
from pathlib import Path

from dan.landing.landing.checks import TEST_TEMPLATE
from dan.landing.landing.roots import lane_rec, test_folders
from dan.landing.landing.zone_integration_steps import zone_integration_steps
from dan.landing.queue.units import lane_test_key
from dan.landing.reach.paths import in_scope
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def g7_builder(ports: LandingPorts, team: Team, folder: Path) -> Callable[..., list[tuple[str, str]]]:
    return partial(
        ports.zone_steps,
        team,
        folder,
        in_scope=in_scope,
        zone_tests=partial(zone_integration_steps, ports),
        test_folders=partial(test_folders, ports),
        rit_roots=ports.rit_roots,
        lane_rec=lane_rec,
        lane_test_key=lane_test_key,
        zone_tool=str(ports.here / "zone-tool"),
        test_template=TEST_TEMPLATE,
    )
