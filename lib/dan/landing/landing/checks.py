import shlex

from dan.landing.landing.roots import lane_rec, test_folders
from dan.landing.landing.roots_of_group import roots_of_group
from dan.landing.queue.units import lane_test_key
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts

TEST_TEMPLATE = "make --no-print-directory zone-test-one DIR={dir} CLASS={cls}"


def zone_tests(ports: LandingPorts, team, tree, zone, cls, group="unit", files=(), roots=None):
    if jin2(team.m):
        return []
    lane = lane_rec(team, zone)
    if lane.get("test"):
        cmd = (
            f"{ports.here / 'zone-tool'} job submit --class {cls} --wait 0 --key {shlex.quote(lane_test_key(zone, group))} -- "
            f"sh -c {shlex.quote(lane['test'])}"
        )
        return [(f"tests {zone} (its lane's test)", cmd)]
    tmpl = team.c("test", TEST_TEMPLATE)
    steps = []
    for d in test_folders(ports, team, tree, zone, group, files) if roots is None else roots_of_group(roots, group):
        cmd = tmpl.replace("{dir}", shlex.quote(d)).replace("{zone}", shlex.quote(zone)).replace("{cls}", cls)
        steps.append((f"tests {zone} ({d})", cmd))
    return steps
