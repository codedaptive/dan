# g1_outside_walls: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def g1_outside_walls(team: Team, rec: dict, files: list[str]) -> list[str]:
    """G1's walls verdict (SPEC v5.5 §18 step 3): outside_walls, less each generated file whose input the same change
    edits (the manifest's [land] generated table), unless orchestrator_owns names it, less each ccjin receipt and
    tests list the receipt rule lets cross (jin_receipts_passing, read in rec's tree) on a team that tests through
    ccjin (runs_ccjin); on any other team no receipt crosses. The receipt rule applies whether or not the zone has
    walls or the manifest a generated table."""
    outside = outside_walls(team, rec, files)
    if not outside:
        return outside
    walls = guard_walls(team, rec["zone"])
    generated = generated_key(team.manifest) if walls is not None else None
    crossing = crossing_files(files, walls, generated) if generated else set()
    if runs_ccjin(team):
        crossing |= jin_receipts_passing(rec["tree"], [f for f in outside if f not in crossing])
    return [f for f in outside if f not in crossing]
