# zone_of_file: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def zone_of_file(team, f):
    for z, dirs in team.zones.items():
        if any(d in (".", "") or f == d or f.startswith(d + "/") for d in dirs):
            return z
    return None
