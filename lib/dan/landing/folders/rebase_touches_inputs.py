from pathlib import Path

from dan.landing.checks.context import tool_check_base
from dan.landing.checks.record import git_stdout, own_diff_paths
from dan.landing.folders.move_meets_inputs import move_meets_inputs
from dan.landing.folders.select_affected import select_affected
from dan.landing.shared.commands import GATE, die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def rebase_touches_inputs(ports: LandingPorts, team: Team, rec: dict, checked: str, partners: bool) -> bool:
    tree = Path(rec["tree"])
    rec.pop("unresolved", None)
    rec.pop("selection_incomplete", None)
    try:
        zone_tip = tool_check_base(ports, team, tree)
        inputs = own_diff_paths(ports, team, tree, zone_tip, rec.get("paths"))
        if partners:
            inputs += git_stdout(ports, tree, "diff", "--name-only", f"{zone_tip}...{rec['base']}").splitlines()
        names = git_stdout(ports, tree, "diff", "--name-only", "-z", "--no-renames", checked, "HEAD")
        moved = list(filter(None, names.split("\0")))
        selection = select_affected(ports, tree, [inputs, moved], team.c("test_globs", []))
    except (RuntimeError, OSError, KeyError, ValueError) as error:
        die(ports, f"join {rec['wo']}: move not compared: {error}", GATE)
    rec["unresolved"] = selection.unresolved
    rec["selection_incomplete"] = selection.unresolved > 0
    if selection.unresolved:
        print(f"selection incomplete {rec['wo']}: ccting left {selection.unresolved} references unresolved; "
              "the selected checks run and the zone's tests stay required")
    inputs_tests, moved_tests = selection.tests
    return move_meets_inputs(inputs, inputs_tests, moved, moved_tests)
