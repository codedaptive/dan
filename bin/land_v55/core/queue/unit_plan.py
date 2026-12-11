# unit_plan: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def unit_plan(group: str = "unit") -> Callable[[Path, str], list]:
    """zone-tool's runs for an owned file in a run of group (unit, or G4's integration) with the switch on (D507):
    empty when the file is no test the plan can place in that group (a script or shell test of another group, or a
    file the plan does not run). An unnamed pytest file is listed for every group: the kinds plugin decides its group
    at collection (share/codeteam_kinds_pytest_select.py)."""
    zt = zone_tool()
    return lambda path, rel: zt._test_one_plan(path, rel, True, group, True)[0]
