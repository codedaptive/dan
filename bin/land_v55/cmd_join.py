from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# join's exit when the join stands but the zone folder sync after it failed; 1, 2, 3 and 5 are taken.
SYNC_FAILED = 4


def cmd_join(team, a):
    """Bring a request folder's last committed change, with the ccjin receipts saved since (carry_receipts says
    how), onto its zone (SPEC v5.5 §5.2-5.3, S-92); the test records the zone tool wrote are taken out of the
    request's commits and left out of the uncommitted check, except for a team that runs ccjin (runs_ccjin), whose
    receipts are work and ride the commits, so a root test record is work there too (SPEC-tatertot-stage5 §4 5.1).
    Exit 0 joined; 4 joined and recorded, but the zone folder sync after it failed (one stderr line names it, as it
    does for a move or conflict whose sync failed); 3 rebased onto the moved zone, so the request's tests run again
    first; 2 conflicted. A landing set member's request (set_join, §17 step 3) exits 3 when it was rebased, its
    folder was not on a merge with
    each partner's side (the partner's open set-member folder's committed work when there is one, else the partner
    zone's newest commit; a folder whose rebased commits hold only receipts under validation/jin/ counts as on it
    when each such commit sat on each partner's side), or a partner's side differs from the one G1 last ran with in
    a path of the member zone's scope, the folder now on that merge where G1 runs before it joins again, and 0 when
    G1 had passed on that merge and the zone moved to it; a request in a member zone is restamped first
    (restamp_set_member). Every outcome saves the record with zone_boundary: the zone commit read under the ZIT
    lock, or the boundary already recorded where zone_boundary.py keeps it. A join then removes the folder, its
    build output with it, and retires the record (_remove_joined_folder); a moved or conflicted request keeps its
    folder."""
    host.require_v55("join", team)
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        host.die(f"{a.wo} is not a request folder")
    cfg = host.jj_config(team)
    ccjin = host.runs_ccjin(team)
    with host.jj_failures(f"join {a.wo}"):
        if not ccjin:
            host.untrack_test_records(rec, cfg)
        host.carry_receipts(team, rec, cfg)
    dirty = host.uncommitted(rec, except_records=not ccjin)
    if dirty:
        host.die(f"join {a.wo}: uncommitted changes in {rec['tree']}; commit them (jj commit) first\n{dirty[:800]}")
    bookmark = rec["bookmark"]
    with host.jj_failures(f"join {a.wo}"):
        host.restamp_set_member(team, rec, cfg)
    if "v55_set" in rec:
        result = host.set_join(team, rec, cfg)
        if result.status == "conflicted":
            _conflicted(f"conflicted {a.wo}: resolve, test, join again", result.conflicts)
        if result.status == "joined":
            print(f"joined {a.wo}: {bookmark}")
            _remove_joined_folder(team, rec, cfg)
            return
        with host.jj_failures(f"join {a.wo}"):
            sides = _partner_sides(team, rec, cfg)
        print(f"moved {a.wo}: run G1 on the merge with {sides}, then join again")
        host.sys.exit(host.GATE)
    jj = host.codeteam_jj
    with host.jj_failures(f"join {a.wo}"), jj.zit_lock(team.repo, bookmark):
        # Under the lock the zone cannot move, so this is the commit the request is rebased onto or already sits on.
        rec["zone_boundary"] = host.zone_boundary(
            rec, host.git(rec["tree"], "rev-parse", bookmark).stdout.strip() if jj.history() == "ccwuji"
            else jj._log(rec["tree"], bookmark, "commit_id", cfg, None), cfg)
        # `@-`: after `jj commit` the folder's `@` is an empty change on top of the request's work. The ZIT lock is
        # held here and is not re-entrant, so join is told not to take it again.
        result = jj.join(team.repo, rec["tree"], "@-", bookmark, config=cfg, lock=lambda _path: host.nullcontext())
    if result.status == "joined":
        rec["joined"] = host.now()
    team.save_wo(rec)
    if result.status == "joined":
        print(f"joined {a.wo}: {bookmark}")
        _remove_joined_folder(team, rec, cfg)
        if _sync_warning(a.wo, result):
            host.sys.exit(SYNC_FAILED)
        return
    _sync_warning(a.wo, result)
    if result.status == "moved" and not result.conflicts:
        print(f"moved {a.wo}: rebased onto {bookmark}; run the request's tests again, then join again")
        host.sys.exit(host.GATE)
    _conflicted(f"moved {a.wo}: rebased onto {bookmark} with conflicts; resolve, test, join again"
                if result.status == "moved" else f"conflicted {a.wo}: resolve, test, join again", result.conflicts)


def _partner_sides(team: Team, rec: dict, cfg: Path) -> str:
    """Each partner side set_join merged (merge_parents[1:], in rec["partners"]' order), named as its open folder's
    wo when it is not the partner zone's commit and the zone's landing set still names that wo, else as
    zone/<partner> (a set that has ended names no member)."""
    members = {member["zone"]: member["wo"]
               for member in (host.zone_set(team, rec["zone"]) or {}).get("members", [])}
    return " ".join(f"zone/{p}" if side == host.codeteam_jj._log(rec["tree"], f"zone/{p}", "commit_id", cfg, None)
                    else members.get(p, f"zone/{p}")
                    for p, side in zip(rec["partners"], rec["merge_parents"][1:]))


def _remove_joined_folder(team: Team, rec: dict, cfg: Path) -> None:
    """Remove a joined request's folder and retire its record (removed_by "join"). A removal that fails prints
    `kept <wo>: <reason>` and leaves the record live with "joined", so zit's remove_joined tries again on its
    next pass; the join stands either way."""
    try:
        host.remove_request_tree(team, rec, cfg)
    except (host.codeteam_jj.JjError, OSError) as e:      # OSError: remove_kept_tree's rmtree
        reason = str(e)
    except SystemExit:
        # host.die has already printed why on stderr.
        reason = f"{rec['tree']} not removed"
    else:
        host.retire_request(team, rec, "join", quiet=True)
        return
    print(f"kept {rec['wo']}: {reason}")


def _sync_warning(wo: str, result) -> bool:
    """Print one stderr line when the zone folder sync after the join or rebase failed (the join result's warning,
    the sync error's text, its lines joined by "; "); say whether it did."""
    warning = getattr(result, "warning", None)
    if not warning:
        return False
    detail = "; ".join(line.strip() for line in warning.splitlines() if line.strip())
    print(f"{wo}: zone folder sync failed: {detail}", file=host.sys.stderr)
    return True


def _conflicted(heading: str, conflicts: dict) -> None:
    """Print the heading and each conflicted commit with its paths, then exit 2."""
    print(heading)
    for commit, paths in conflicts.items():
        print(f"  {commit} {', '.join(paths)}")
    host.sys.exit(host.CONFLICT)
