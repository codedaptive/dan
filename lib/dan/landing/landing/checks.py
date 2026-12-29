import shlex

from dan.landing.landing.roots import lane_rec, test_folders
from dan.landing.landing.step_folders import step_folders
from dan.landing.queue.units import lane_test_key
from dan.landing.shared.slot_run import SlotRun
from dan.landing.shared.slot_tool_until_buildq import SlotToolUntilBuildq
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.testsel.kinds import kinds_by_name

TEST_TEMPLATE = "make --no-print-directory zone-test-one DIR={dir} CLASS={cls}"


def zone_tests(ports: LandingPorts, team, tree, zone, cls, group="unit", files=(), roots=None):
    if jin2(team.m):
        return []
    slot = str(ports.here / SlotToolUntilBuildq.TOOL)
    lane = lane_rec(team, zone)
    if lane.get("test"):
        cmd = (
            f"{ports.here / 'zone-tool'} job submit --class {cls} --wait 0 --key {shlex.quote(lane_test_key(zone, group))} -- "
            f"sh -c {shlex.quote(lane['test'])}"
        )
        return [(f"tests {zone} (its lane's test)", SlotRun.command(slot, cmd, cls))]
    tmpl = team.c("test", TEST_TEMPLATE)
    steps = []
    memo = {}
    if roots is None:
        roots = test_folders(ports, team, tree, zone, group, files, memo=memo)
    folders = step_folders(ports, tree, roots, group, kinds_by_name(team.m.get("env", {})), memo=memo)
    for d in folders:
        cmd = tmpl.replace("{dir}", shlex.quote(d)).replace("{zone}", shlex.quote(zone)).replace("{cls}", cls)
        steps.append((f"tests {zone} ({d})", SlotRun.command(slot, cmd, cls)))
    return steps
