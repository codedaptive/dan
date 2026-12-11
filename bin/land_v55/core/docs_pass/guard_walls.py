# guard_walls: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def guard_walls(team, zone):
    """The zone guard's own walls for a zone (share/lane_walls.py), so landing and the guard give a
    reference doc to the same zone (problem 26, 2026-11-08: ARIA_MCP_SERVER_SPEC.md was aria-mcp-server's to the guard
    and nobody's to landing). None when they cannot be read. A zone from a manifest glob (`apps/*`) has no lane record
    of its own, so its folder comes from team.zones, as the guard's CODETEAM_ZONE does (moot #3924, 2026-11-12: with
    an empty zone, zone-docs.json's INSTALLER -> apps/mootx01 matched nobody and landing refused mootx01's own doc)."""
    share = str(HERE.parent / "share")
    if share not in sys.path:
        sys.path.append(share)
    try:
        import lane_walls
        lane = lane_rec(team, zone)
        path = lane.get("path", "") if lane else next(iter(team.zones.get(zone) or []), "")
        return lane_walls.load_walls(lane=zone, zone=path, owns=lane.get("owns") or [],
                                     team_json=team.root / "team" / "team.json", codeteam_home=HERE.parent,
                                     manifest=team.manifest)
    except Exception:
        return None
