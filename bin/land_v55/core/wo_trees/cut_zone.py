# cut_zone: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cut_zone(team: Team, zone: str, wo: str, staff_as_orc: bool, recut: bool = False) -> str:
    """The zone a new work order is cut in; refuses an unknown zone and a work order that exists, unless recut (a v55
    request whose live record already holds its goal and done, cut again: SPEC v5.5 §4 step 1)."""
    if staff_as_orc and zone not in team.zones:
        zone = "orc"                    # a staff session's work order (designer, Kong): the orchestrator's walls
    if zone not in team.zones and zone != "orc":
        die(f"unknown zone {zone}; zones: {', '.join(sorted(team.zones))}")
    if not recut and team.wo_file(wo).exists():
        die(f"work order {wo} exists")
    return zone
