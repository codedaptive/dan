import shlex

from dan.manifest.reader import runs_ccjin
from dan.landing.landing.roots import lane_rec, test_folders
from dan.landing.queue.units import lane_test_key
from dan.landing.shared.commands import die
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts

TEST_TEMPLATE = "make --no-print-directory zone-test-one DIR={dir} CLASS={cls}"


def zone_tests(ports: LandingPorts, team, tree, zone, cls, group="unit", files=(), roots=None):
    """A zone's test steps. On a team that runs ccjin, one `ccjin run <id>...` step with the zone's check ids at the
    group's level (zone_check_ids; unit: unit, integration: zone), none when it has no id there, and a refusal naming
    a check file that cannot be read. Otherwise its lane's
    own `test` command when the manifest gives one (forge), run through the build queue; otherwise one zone-test-one per
    test root: roots when the caller gives them (zit_passes' roots of a zone the manifest does not name), else each test root of the zone that files, what the landing changed, reach
    (test_folders: a package, a crate, a tests folder or the zone's own path, every crate of a two-port kit, and the
    packages below a plain owned folder that hold a changed file; with no files, every owned root and its kit's crates;
    no step when no root applies).
    Owned files and plain folders (Makefile, scripts/, Hooks/) are walls, not tests: the type check covers them. (2026-11-08: forge's
    tooling lane owns ten such paths, and each was run as a test.)"""
    if jin2(team.m):
        return []
    if runs_ccjin(team):
        try:
            ids = ports.zone_check_ids(team, tree, zone, "zone" if group == "integration" else "unit")
        except ValueError as error:
            die(ports, f"tests {zone}: check file {error}")
        return (
            [(f"tests {zone} (ccjin)", shlex.join([ports.find_tool("ccjin")[0] or "ccjin", "run", *ids]))]
            if ids
            else []
        )
    lane = lane_rec(team, zone)
    if lane.get("test"):
        cmd = (
            f"{ports.here / 'zone-tool'} job submit --class {cls} --wait 0 --key {shlex.quote(lane_test_key(zone, group))} -- "
            f"sh -c {shlex.quote(lane['test'])}"
        )
        return [(f"tests {zone} (its lane's test)", cmd)]
    tmpl = team.c("test", TEST_TEMPLATE)
    steps = []
    for d in test_folders(ports, team, tree, zone, group, files) if roots is None else roots:
        cmd = tmpl.replace("{dir}", shlex.quote(d)).replace("{zone}", shlex.quote(zone)).replace("{cls}", cls)
        steps.append((f"tests {zone} ({d})", cmd))
    return steps
