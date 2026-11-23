# g1_outside_walls: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def g1_outside_walls(team: Team, rec: dict, files: list[str]) -> list[str]:
    """G1's walls verdict (SPEC v5.5 §18 item 3): outside_walls, less each generated file whose input the same change
    edits (the manifest's [land] generated table), unless orchestrator_owns names it."""
    outside = outside_walls(team, rec, files)
    if not outside:
        return outside
    walls = guard_walls(team, rec["zone"])
    if walls is None:
        return outside
    # share/ is on sys.path: bin/codeteam-land puts it there.
    from codeteam_generated_key import generated_key
    generated = generated_key(team.manifest)
    if not generated:
        return outside
    from codeteam_generated_crossing import generated_crossing
    allowed, _ = generated_crossing(files, walls, generated)
    crossing = {f for f in allowed if not walls.orchestrator_owned(f)}
    return [f for f in outside if f not in crossing]
