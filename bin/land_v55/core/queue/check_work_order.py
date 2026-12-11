# check_work_order: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def check_work_order(team: Team, rec: dict, partners=()) -> list[str]:
    """Refuse edits outside the zone's walls before spending a build slot or merging integration (SPEC v5.5 §17: each
    zone keeps its own walls). The walls are read as the zone guard reads them (§18 step 3, "Three readings of the
    walls"; outside_walls): orchestrator_owns first, the zone's reference docs only in the guard's reference folders,
    a lock file anywhere unless orchestrator_owns names it (only when the guard's walls can be read), and for orc no
    file inside a code package folder but a docs-stamp cut's own recorded documents (stamp_cut_paths), each such file
    listed with the lane whose area covers it, or "no lane". A generated file outside the zone lands with the change
    that edits its input, unless the manifest's orchestrator_owns names it, and, on a team that tests through ccjin
    (runs_ccjin), a ccjin receipt (or the tests list it names) under validation/jin/ lands when ccjin accepts it for a
    declared check, or when the request removes a receipt or a tests list while the request's commit holds an accepted
    receipt for that check; on any other team
    no receipt lands (§18; g1_outside_walls). partners are the other set members'
    records: a commit on a partner's own first-parent chain and not on rec's is the partner's, walled in the
    partner's check; every other commit, a fast-forward onto a partner's tip included, is rec's, and so is a
    hand-made edit in a merge commit itself (work_order_files, own_commits)."""
    if out(rec["tree"], "status", "--porcelain", "--untracked-files=no"):
        die(f"{rec['wo']}: the tree has uncommitted changes; commit them first")
    files = work_order_files(team, rec, partners)
    if not files and not declares_doc_level(team, rec):
        die(f"{rec['wo']}: nothing to land: no change against {team.integration}. A work order that only states a "
            "document's level lands with `Doc-Level: <repo path> <level>` in its own commit.")
    outside = g1_outside_walls(team, rec, files)
    if outside:
        if rec["zone"] == "orc":
            outside = [f"{f} ({_package_lane(team, f)})" for f in outside]
        die(f"{rec['wo']}: changes files outside zone {rec['zone']} (walls):\n  " + "\n  ".join(outside) +
            "\nThose go to their zone as a work order of its own.")
    return files


def _package_lane(team: Team, f: str) -> str:
    """"lane <name>" for the first lane of team.zones whose dirs cover f (orc itself and whole-repo dirs skipped), or
    "no lane"."""
    lane = next((z for z, dirs in team.zones.items() if z != "orc"
                 for d in dirs if d not in (".", "") and path_matches(f, d)), None)
    return f"lane {lane}" if lane else "no lane"
