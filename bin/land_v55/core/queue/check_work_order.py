# check_work_order: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def check_work_order(team: Team, rec: dict, partners=()) -> list[str]:
    """Refuse edits outside the zone before spending a build slot or merging integration. The zone guard's own
    exceptions hold here too (R-3): the zone's reference docs, and a lock file anywhere unless the manifest's
    orchestrator_owns names it, so a work order can commit the lock its build regenerates (D431; Orc-Moot #4568, D540).
    A generated file outside the zone lands with the change that edits its input, unless the manifest's
    orchestrator_owns names it, and a ccjin receipt (or the tests list it names) under validation/jin/ lands when
    ccjin accepts it for a declared check, or when the request removes a receipt or a tests list while the tree holds
    an accepted receipt for that check (SPEC v5.5 §18; g1_outside_walls). partners are the other set members' records: a commit on a
    partner's own first-parent chain and not on rec's is the partner's, walled in the partner's check; every other
    commit, a fast-forward onto a partner's tip included, is rec's, and so is a hand-made edit in a merge commit itself
    (work_order_files, own_commits)."""
    if out(rec["tree"], "status", "--porcelain", "--untracked-files=no"):
        die(f"{rec['wo']}: the tree has uncommitted changes; commit them first")
    files = work_order_files(team, rec, partners)
    if not files and not declares_doc_level(team, rec):
        die(f"{rec['wo']}: nothing to land: no change against {team.integration}. A work order that only states a "
            "document's level lands with `Doc-Level: <repo path> <level>` in its own commit.")
    outside = g1_outside_walls(team, rec, files)
    if outside:
        die(f"{rec['wo']}: changes files outside zone {rec['zone']} (walls):\n  " + "\n  ".join(outside) +
            "\nThose go to their zone as a work order of its own.")
    return files
