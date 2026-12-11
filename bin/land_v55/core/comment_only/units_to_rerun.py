# units_to_rerun: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def units_to_rerun(zone_dirs: dict[str, list[str]], members: list[tuple[str, list[str]]]) -> list[str]:
    zones = []
    for zone, files in members:
        if zone not in zones and touches_zone(zone_dirs, files, zone):
            zones.append(zone)
    return zones
