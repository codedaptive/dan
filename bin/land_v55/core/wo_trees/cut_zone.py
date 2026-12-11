# cut_zone: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cut_zone(team: Team, zone: str, wo: str, staff_as_orc: bool, recut: bool = False) -> str:
    """The zone a new work order is cut in; refuses an unknown zone and a work order that exists. A recut (a v55
    request whose live record already holds its goal and done, cut again: SPEC v5.5 §4 step 1) passes only when the
    live record's own zone is the zone cut and its request folder there is gone, so a cut never writes over the record
    of a request whose folder is still there, nor moves a request to another zone."""
    if staff_as_orc and zone not in team.zones:
        zone = "orc"                    # a staff session's work order (designer, Kong): the orchestrator's walls
    if zone not in team.zones and zone != "orc":
        die(f"unknown zone {zone}; zones: {', '.join(sorted(team.zones))}")
    if team.wo_file(wo).exists() and not (recut and team.wo(wo).get("zone") == zone
                                          and not (team.root / "wo" / zone / wo).exists()):
        die(f"work order {wo} exists")
    return zone
