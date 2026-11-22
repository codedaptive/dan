# outside_walls: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def outside_walls(team: Team, rec: dict, files: list[str]) -> list[str]:
    """Of files, those outside the work order's zone: not in it, not its reference docs, not a doc or lock file the
    zone guard lets it edit (check_work_order's rule; doc-fix's too, D574), and not a generated file whose input the
    same change edits (the manifest's [land] generated table, SPEC v5.5 §18) unless orchestrator_owns names it.
    Nothing for an orc work order."""
    if rec["zone"] == "orc":
        return []
    own_docs = set(zone_docs(team, rec["tree"], rec["zone"]))
    walls = guard_walls(team, rec["zone"])
    outside = [f for f in files if not in_zone(team, f, rec["zone"]) and f not in own_docs
               and not (walls and (walls.owns_doc(f) or walls.lockfile(f)))]
    if not outside or walls is None:
        return outside
    # guard_walls has put share/ on sys.path.
    from codeteam_generated_key import generated_key
    generated = generated_key(team.manifest)
    if not generated:
        return outside
    from codeteam_generated_crossing import generated_crossing
    allowed, _ = generated_crossing(files, walls, generated)
    crossing = {f for f in allowed if not walls.orchestrator_owned(f)}
    return [f for f in outside if f not in crossing]
