from zone_guard.config import CT_HOME, ENV_OWNS, LANE, TEAM_ROOT, ZONE   # before lane_walls: it puts share/ on sys.path
from lane_own_owns import lane_own_owns                          # the lane's current owns, team.json first
from lane_walls import load_walls                                # the ownership rule, shared with push-up
from zone_guard import state
from zone_guard.manifest import manifest


def lane_rule():
    """The lane's ownership facts (lane_walls.Walls), built on first use, never at import. Its owns
    are team.json's for the lane (it follows the manifest, refreshed at promote), else CODETEAM_OWNS."""
    if state._WALLS is None:
        team_json = TEAM_ROOT / "team" / "team.json" if TEAM_ROOT else None
        state._WALLS = load_walls(lane=LANE, zone=ZONE, owns=lane_own_owns(team_json, LANE, ENV_OWNS),
                                  team_json=team_json, codeteam_home=CT_HOME, manifest=manifest())
    return state._WALLS
