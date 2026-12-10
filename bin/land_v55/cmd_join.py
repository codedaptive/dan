from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# join's exit when the join stands but the zone folder sync after it failed; 1, 2, 3 and 5 are taken.
SYNC_FAILED = 4


def cmd_join(team, a):
    """Bring a request folder's last committed change, with the ccjin receipts saved since (carry_receipts says
    how), onto its zone (SPEC v5.5 §5.2-5.3, S-92, §17 "On ccwuji" step 3); the test records the zone tool wrote are
    left out of the uncommitted check, except for a team that runs ccjin (runs_ccjin), whose receipts are work and ride
    the commits, so a root test record is work there too (SPEC-tatertot-stage5 §4 5.1). The join runs `ccwuji join`
    with `--with` for each partner the request names (request_partners, in Wuji's names: wuji_partner), under the ZIT
    lock of every zone it rewrites under (_join_under_locks). Before anything moves, the request's last commit must
    have a passing tool-check (require_tool_check: else exit 3, nothing moved and the record not saved; SPEC v5.5 §5
    step 1), and a rebase with no conflicts keeps that pass when the request's own diff is byte-identical
    (carry_tool_check). Exit 0 joined; 4 joined and recorded, but the zone
    folder sync after it failed (one stderr line names the sync error, as it does for a move or conflict whose sync
    failed); 3 rebased, so the request's tests run again first (unless only partner commits outside the zone's reach
    moved: join then runs once more at once, and exits 3 only if that second join is a rebase too), or a partner
    conflicted and nothing moved, or the set changed while the locks were taken and nothing was rewritten, or no
    passing tool-check and nothing moved; 2 conflicted. Every outcome but a changed set and a missing tool-check saves the record with zone_boundary: the zone commit read under the ZIT locks, or the
    boundary already recorded where zone_boundary.py keeps it. A join then removes the folder, its build output with
    it, and retires the record (_remove_joined_folder), before any sync failure is reported; a moved or conflicted
    request keeps its folder."""
    host.require_v55("join", team)
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        host.die(f"{a.wo} is not a request folder")
    ccjin = host.runs_ccjin(team)
    with host.jj_failures(f"join {a.wo}"):
        host.carry_receipts(team, rec)
    dirty = host.uncommitted(rec, except_records=not ccjin)
    if dirty:
        host.die(f"join {a.wo}: uncommitted changes in {rec['tree']}; commit them (ccwuji save) first\n{dirty[:800]}")
    row = host.require_tool_check(team, rec)
    bookmark = rec["bookmark"]
    result = _join_under_locks(team, rec)
    if result.status == "joined":
        rec["joined"] = host.now()
    team.save_wo(rec)
    if result.status == "joined":
        print(f"joined {a.wo}: {bookmark}")
        _remove_joined_folder(team, rec)
        if _sync_warning(a.wo, result):
            host.sys.exit(SYNC_FAILED)
        return
    _sync_warning(a.wo, result)
    if result.status == "moved" and not result.conflicts:
        host.carry_tool_check(team, rec, row)
        print(f"moved {a.wo}: rebased onto {bookmark}; run the request's tests again, then join again")
        host.sys.exit(host.GATE)
    _conflicted(f"moved {a.wo}: rebased onto {bookmark} with conflicts; resolve, test, join again"
                if result.status == "moved" else f"conflicted {a.wo}: resolve, test, join again", result.conflicts)


def _join_under_locks(team: Team, rec: dict):
    """Take the ZIT lock of each zone the join rewrites under (_join_view), in zone-name order, waiting for each, and
    hold them all for the whole join, so two partners' joins never wait on each other in a circle. Under the locks
    read the set, partners and zones again: when any of them differs (the set named again, ended, renamed or its
    members changed), exit 3 before anything is rewritten, and the next join reads the set afresh (SPEC v5.5 §17
    step 3). When the join answers moved and the G1 pass stands (pass_stands: only partner commits that touch nothing
    in the zone's reach moved), join once more, still under the locks, and return that answer (SPEC v5.5 §17 step 3,
    "A pass stands"). A partner that conflicts (ccwuji join's "refused" answer naming the partner) saves the record
    and exits 3, with nothing moved."""
    wo, bookmark = rec["wo"], rec["bookmark"]
    seen = _join_view(team, rec)
    with host.jj_failures(f"join {wo}"), host.ExitStack() as locks:
        for zone in seen[1]:
            locks.enter_context(host.codeteam_jj.zit_lock(team.repo, f"zone/{zone}"))
        partners, zones, landing_set = _join_view(team, rec)
        if (partners, zones, landing_set) != seen:
            host.die(f"join {wo}: the landing set changed during the join; nothing was rewritten; join again",
                     host.GATE)
        # Under the locks the zone cannot move, so this is the commit the request is rebased onto or already sits on.
        rec["zone_boundary"] = host.zone_boundary(rec, host.git(rec["tree"], "rev-parse", bookmark).stdout.strip())
        before = _partner_status(rec["tree"]) if partners else None

        def join():
            # The ZIT locks are held here and are not re-entrant, so join is told not to take its own again.
            return host.codeteam_jj.join(team.repo, rec["tree"], "@-", bookmark,
                                         lock=lambda _path: host.nullcontext(),
                                         with_=tuple(host.wuji_partner(word) for word in partners))
        try:
            result = join()
            return join() if host.pass_stands(team, rec, before, result) else result
        except host.codeteam_jj.JjError as error:
            answer = error.answer
            if not (isinstance(answer, dict) and answer.get("outcome") == "refused" and "partner" in answer):
                raise
        team.save_wo(rec)
        print(f"refused {wo}: partner {answer['partner']} conflicts in {', '.join(answer.get('files', ()))}; "
              "nothing moved; resolve with the partner, then join again")
        host.sys.exit(host.GATE)


def _partner_status(tree: str) -> dict | None:
    """`ccwuji status` in the request folder, whose partner tips are what G1 ran on; None when the folder is missing
    or ccwuji refuses."""
    if not host.Path(tree).is_dir():
        return None
    try:
        return host.codeteam_jj.codeteam_ccwuji(["status"], tree, actor=None)
    except host.codeteam_jj.JjError:
        return None


def _join_view(team: Team, rec: dict) -> tuple[list[str], list[str], tuple | None]:
    """What the join acts on: the request's partners (request_partners: "<zone>" or "<zone>/<request>"); the zones
    its join rewrites under, sorted by name (its own zone, each member zone of its landing set and each partner's
    zone); and its landing set as zone_set returns it (name, members in order, "named" stamp; None when no set)."""
    partners = host.request_partners(team, rec["zone"], rec["wo"])
    record = host.zone_set(team, rec["zone"])
    members = [member["zone"] for member in record["members"]] if record else []
    landing_set = (record["name"], record["members"], record.get("named")) if record else None
    return partners, sorted({rec["zone"], *members, *(partner.split("/", 1)[0] for partner in partners)}), landing_set


def _remove_joined_folder(team: Team, rec: dict) -> None:
    """Remove a joined request's folder and retire its record (removed_by "join"). A removal that fails prints
    `kept <wo>: <reason>` and leaves the record live with "joined", so zit's remove_joined tries again on its
    next pass; the join stands either way."""
    try:
        host.remove_request_tree(team, rec)
    except (host.codeteam_jj.JjError, OSError) as e:      # OSError: remove_request_tree's rmtree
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
