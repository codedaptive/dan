# outside_walls: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def outside_walls(team: Team, rec: dict, files: list[str]) -> list[str]:
    """Of files, those outside the work order's zone: not in it, not its reference docs, and not a doc, lock file or
    lane_shared path (the manifest's top-level lane_shared, unless the orchestrator owns it) the zone guard lets it
    edit (check_work_order's rule; doc-fix's too, D574). Nothing for an orc work order."""
    if rec["zone"] == "orc":
        return []
    own_docs = set(zone_docs(team, rec["tree"], rec["zone"]))
    walls = guard_walls(team, rec["zone"])
    return [f for f in files if not in_zone(team, f, rec["zone"]) and f not in own_docs
            and not (walls and (walls.owns_doc(f) or walls.lockfile(f) or walls.lane_shared_path(f)))]
