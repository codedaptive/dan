import shlex
from collections.abc import Callable
from pathlib import Path

from dan.landing.landing.roots import lane_rec
from dan.ports.landing import LandingPorts
from dan.zone.plan import plan_tests


def lane_test_key(zone: str, group: str) -> str:
    """The record key of a lane's own test command. A group other than unit adds zone.mk's ` test-group=<group>`
    word (ZONE_TEST_GROUP_KEY), so an integration run is a group record that never counts as unit evidence."""
    return f"lane {zone}" + (f" test-group={group}" if group != "unit" else "")


def lane_owns_join(team, zone: str, *, ports: LandingPorts) -> str:
    """The lane's owns as the manifest gives them now, joined by ":" as a session's CODETEAM_OWNS is (bin/codeteam's
    launch script)."""
    return ":".join(lane_rec(team, zone).get("owns", []))


def unit_plan(group: str='unit', *, ports: LandingPorts) -> Callable[[Path, str], list]:
    """zone-tool's runs for an owned file in a run of group (unit, or G4's integration) with the switch on (D507):
    empty when the file is no test the plan can place in that group (a script or shell test of another group, or a
    file the plan does not run). An unnamed pytest file is listed for every group: the kinds plugin decides its group
    at collection (dan.program.kinds)."""
    return lambda path, rel: plan_tests(path, rel, True, group, True, ports=ports.zone_ports())[0]


def root_run_step(team, zone: str, cls: str, *, ports: LandingPorts) -> tuple[str, str]:
    """A lane's root run at class cls: `zone-test-one DIR=.` from the team's test template, which runs every
    owned test once in the run's group (zone-tool test-one). G4's integration steps (zone_zit_steps)
    take it. It carries CODETEAM_KINDS_BY_NAME=1 and CODETEAM_OWNS."""
    from dan.landing.landing.checks import TEST_TEMPLATE

    owns = shlex.quote(lane_owns_join(team, zone, ports=ports))
    return (f"tests {zone} (.)", f"CODETEAM_KINDS_BY_NAME=1 CODETEAM_OWNS={owns} "
            + team.c("test", TEST_TEMPLATE).replace("{dir}", ".").replace("{zone}", shlex.quote(zone))
            .replace("{cls}", cls))
