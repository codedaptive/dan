# step_owner: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def step_owner(team, name: str) -> str:
    """The zone whose tests a test step ran: the zone it names, or the zone owning its folder, else "orc" (R-26)."""
    if name.startswith(ZONE_TEST_PREFIXES):
        return name.split(" ", 1)[1].split(" (", 1)[0]
    return zone_of_file(team, name.split(" (", 1)[1][:-1]) or "orc"
