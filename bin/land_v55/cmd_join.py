from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_join(team, a):
    """Bring a request folder's last committed change, with the ccjin receipts saved since (carry_receipts says
    how), onto its zone (SPEC v5.5 §5.2-5.3, S-92); the test records the zone tool wrote are left out of the
    uncommitted check, except for a team that runs ccjin (runs_ccjin), whose receipts are work and ride the commits,
    so a root test record is work there too (SPEC-tatertot-stage5 §4 5.1). Exit 0 joined; 3 rebased onto the moved
    zone, so the request's tests run again first; 2 conflicted. Exit 2 also, before the zone is read, when a landing
    set holds the request's zone (zone_set) or its record names a set ("v55_set"): landing sets on ccwuji come with
    wave B, after the switch. Every outcome saves the record with zone_boundary: the zone commit read under the ZIT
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
        host.carry_receipts(team, rec, cfg)
    dirty = host.uncommitted(rec, except_records=not ccjin)
    if dirty:
        host.die(f"join {a.wo}: uncommitted changes in {rec['tree']}; commit them (ccwuji save) first\n{dirty[:800]}")
    bookmark = rec["bookmark"]
    host.zone_set(team, rec["zone"])
    if "v55_set" in rec:
        host.die(f"join {a.wo}: in landing set {rec['v55_set']}: "
                 "landing sets on ccwuji come with wave B, after the switch", host.CONFLICT)
    with host.jj_failures(f"join {a.wo}"), host.codeteam_jj.zit_lock(team.repo, bookmark):
        # Under the lock the zone cannot move, so this is the commit the request is rebased onto or already sits on.
        rec["zone_boundary"] = host.zone_boundary(rec, host.git(rec["tree"], "rev-parse", bookmark).stdout.strip())
        # The ZIT lock is held here and is not re-entrant, so join is told not to take it again.
        result = host.codeteam_jj.join(team.repo, rec["tree"], "@-", bookmark, config=cfg,
                                       lock=lambda _path: host.nullcontext())
    if result.status == "joined":
        rec["joined"] = host.now()
    team.save_wo(rec)
    if result.status == "joined":
        print(f"joined {a.wo}: {bookmark}")
        _remove_joined_folder(team, rec, cfg)
        return
    if result.status == "moved" and not result.conflicts:
        print(f"moved {a.wo}: rebased onto {bookmark}; run the request's tests again, then join again")
        host.sys.exit(host.GATE)
    _conflicted(f"moved {a.wo}: rebased onto {bookmark} with conflicts; resolve, test, join again"
                if result.status == "moved" else f"conflicted {a.wo}: resolve, test, join again", result.conflicts)


def _remove_joined_folder(team: Team, rec: dict, cfg: Path) -> None:
    """Remove a joined request's folder and retire its record (removed_by "join"). A removal that fails prints
    `kept <wo>: <reason>` and leaves the record live with "joined", so zit's remove_joined tries again on its
    next pass; the join stands either way."""
    try:
        host.remove_request_tree(team, rec, cfg)
    except (host.codeteam_jj.JjError, OSError) as e:      # OSError: remove_request_tree's rmtree
        reason = str(e)
    except SystemExit:
        # host.die has already printed why on stderr.
        reason = f"{rec['tree']} not removed"
    else:
        host.retire_request(team, rec, "join", quiet=True)
        return
    print(f"kept {rec['wo']}: {reason}")


def _conflicted(heading: str, conflicts: dict) -> None:
    """Print the heading and each conflicted commit with its paths, then exit 2."""
    print(heading)
    for commit, paths in conflicts.items():
        print(f"  {commit} {', '.join(paths)}")
    host.sys.exit(host.CONFLICT)
