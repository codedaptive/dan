# land_entry: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def land_entry(team: Team, p: Path) -> int:
    """Stage 4 under Lock: merge reviewed members, compare-and-move landing once, then record and clean up. An entry
    whose members' branches moved past their queued tips is held and REFUSED before any merge (merging the queued
    tips would leave the later commits unlanded); each moved member's zone gets one NOTE. A branch that moves after
    that check keeps its branch and tree (cleanup_landing)."""
    entry = json.loads(p.read_text())
    # advance_queue holds a moved owed entry first; the hold here catches a lone entry and a move during a batch run.
    if lane_entry_refused(p, entry, entry_current,
                          lambda q: set_aside_entry(team, q, "no current Stage 2 or Stage 3 record; "
                                                    "moved to queue-stale"),
                          lambda q, e: lane_hold_moved(team, q, e, entry_members(e), zone_session, lane_branch_head)):
        return REFUSED
    members = entry_members(entry)
    recs = {wo: team.wo(wo) for wo, _ in members}
    refusal = v54_orc_refusal(team, [wo for wo, _ in members])
    if refusal:                         # set aside, so advance_queue does not pick the entry again
        set_aside_entry(team, p, refusal)
        print(refusal, file=sys.stderr)
        return REFUSED
    holders = integration_holders(team)
    if any(not team.lab or Path(h).resolve() != team.repo for h in holders):
        die(f"landing or integration is checked out in {', '.join(holders)}; only the landing tool moves them")
    old = out(team.repo, "rev-parse", f"refs/heads/{team.landing}")
    commits, files, conflict = merge_chain(old, members,
        lambda cur, wo, tip: merge_landing_member(team, entry["base"], cur, recs[wo], tip))
    if conflict is not None:
        # merge_chain merged the members before the conflicting one without moving any branch: name those that
        # share a file.
        before = [wo for wo, _ in members[:[wo for wo, _ in members].index(conflict)]
                  if set(files) & set(recs[wo].get("files", []))]
        return landing_conflict(team, p, list(recs.values()), files, conflict,
                                conflicting_landings(team, entry["base"], old, files, [dict(members)[conflict]])
                                + before)
    if not move_landing(team, commits[-1][1], old):
        return REFUSED
    p.unlink()                          # landing moved: cleanup errors must not queue these tips again
    recheck = landing_recheck(team, entry, old, commits[-1][1])
    rows = record_landing_members(team, entry, old, recs, commits, recheck)
    landing_bookkeeping(team, list(recs.values()), rows)
    return 0
