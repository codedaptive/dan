# outside_walls: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def outside_walls(team: Team, rec: dict, files: list[str]) -> list[str]:
    """Of files, those outside the work order's zone, read as the zone guard reads its walls (SPEC v5.5 §17: each zone
    keeps its own walls; §18 step 3, "Three readings of the walls"). A receipt file (receipt_path: validation/jin/
    or .jin/ at the repo root) is outside for every zone, ahead of every rule below (§18 step 3, "Check receipts").
    For an orc work order, the files inside a code package folder of its tree, except that a docs-stamp cut carrying
    the tool's three marks may change its own recorded document paths there (stamp_cut_paths; any other file in a
    package, an after step's included, is still outside). For any other zone, a file is outside
    when the manifest's orchestrator_owns names it, before the zone's other rules; otherwise it is inside when it lies
    in the zone, or is the zone's reference doc in the guard's reference folders, a lock file or a lane_shared path.
    For a walled whole-repo lane, a file the guard's own refused_by gives to another owner is outside first (another
    lane's area or reference doc, or no lane's). With the walls unreadable, only a file in the zone is inside.
    Generated files cross in g1_outside_walls, and accepted receipts too on a team that tests through ccjin
    (runs_ccjin, jin_receipts_passing; nothing under .jin/)."""
    if rec["zone"] == "orc":
        own = stamp_cut_paths(team, rec)
        return [f for f in files if receipt_path(f) or (f not in own and _in_code_package(rec["tree"], f))]
    walls = guard_walls(team, rec["zone"])
    return [f for f in files if receipt_path(f) or not _inside_walls(team, rec["zone"], walls, f)]


def _inside_walls(team: Team, zone: str, walls, f: str) -> bool:
    """f is inside zone's walls (outside_walls' rule for a non-orc zone)."""
    if walls is None:
        return in_zone(team, f, zone)
    if walls.orchestrator_owned(f):
        return False
    if walls.walled():
        import lane_walls
        if lane_walls.refused_by(f, walls) is not None:
            return False
    if in_zone(team, f, zone):
        return True
    return walls.owns_doc(f) or walls.lockfile(f) or walls.lane_shared_path(f)


def _in_code_package(tree: str, f: str) -> bool:
    """f lies in a code package folder of tree: a folder strictly below the tree root holding Cargo.toml,
    Package.swift or pyproject.toml, by the orchestrator guard's own rule (share/claude-hooks/code_package_folder)."""
    hooks = str(HERE.parent / "share" / "claude-hooks")
    if hooks not in sys.path:
        sys.path.append(hooks)
    from code_package_folder import code_package_folder
    return code_package_folder(Path(tree) / f, tree) is not None
