# lane_rec: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def lane_rec(team, zone):
    for lane in team.m.get("lanes", []):
        if (lane.get("name") or os.path.basename(lane.get("path", ""))) == zone:
            return lane
    return {}
