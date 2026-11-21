# unit_plan: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def unit_plan() -> Callable[[Path, str], list]:
    """zone-tool's runs for an owned file in a unit run with the switch on (D507): empty when the file is no test."""
    zt = zone_tool()
    return lambda path, rel: zt._test_one_plan(path, rel, True, "unit", True)[0]
