from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# join's exit when the join stands but the zone folder sync after it failed; 1, 2, 3 and 5 are taken.
SYNC_FAILED = 4


def cmd_join(team, a):
    """Bring a request folder's last commit, with the ccjin receipts saved since (carry_receipts), onto its zone
    (SPEC v5.5 §5.2-5.3, S-92, §17 "On ccwuji" step 3). The zone tool's test records are left out of the uncommitted
    check, except on a team that runs ccjin (runs_ccjin), whose receipts ride the commits (SPEC-tatertot-stage5 §4
    5.1). The commit must have a passing tool-check (require_tool_check: else exit 3, nothing moved, record not saved;
    SPEC v5.5 §5 step 1); `ccwuji join --with` each partner (request_partners, wuji_partner) runs under the ZIT lock
    of every zone it rewrites under (_join_under_locks), and a rebase with no conflicts keeps the pass when the own
    diff is byte-identical (carry_tool_check). Exit 0 joined; 4 joined, but the zone folder sync after it failed (one
    stderr line names the error, as for a move or conflict whose sync failed); 3 rebased, so tool-check or the tests
    run again first, or a partner conflicted, the set changed under the locks, or no passing tool-check, with nothing
    moved; 2 conflicted, or ccwuji refused the join because the zone is paused (exit_on_paused; the join settles no
    pause), naming its folder (and files, as status reads them). Every outcome but a changed set, a missing tool-check
    or a paused zone saves the record with zone_boundary (the zone commit read under the locks, or the one
    zone_boundary.py already keeps). A join removes the folder and its build output and retires the record
    (_remove_joined_folder) before any sync failure is reported; a moved or conflicted request keeps its folder."""
    host.require_v55("join", team)
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        host.die(f"{a.wo} is not a request folder")
    with host.jj_failures(f"join {a.wo}"):
        host.carry_receipts(team, rec)
    if dirty := host.uncommitted(rec, except_records=not host.runs_ccjin(team)):
        host.die(f"join {a.wo}: uncommitted changes in {rec['tree']}; commit them (ccwuji save) first\n{dirty[:800]}")
    row = host.require_tool_check(team, rec)
    bookmark = rec["bookmark"]
    result = _join_under_locks(team, rec, row)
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


def _join_under_locks(team: Team, rec: dict, row: dict):
    """Take the ZIT lock of each zone the join rewrites under (_join_view), in zone-name order, and hold them all for
    the whole join, so two partners' joins never wait on each other in a circle. Under the locks read the set,
    partners and zones again: when any differs, exit 3 before anything is rewritten (SPEC v5.5 §17 step 3). When the
    join moved and G1 stands (pass_stands, or ccjin's proven verdicts on the rebased code: g1_stands), carry the
    tool-check onto the rebased folder (carry_tool_check): carried, join once more and return that answer; not
    carried, exit 3. A partner that conflicts saves the record and exits 3; a paused zone exits 2 (exit_on_paused)."""
    wo, bookmark = rec["wo"], rec["bookmark"]
    seen = _join_view(team, rec)
    with host.jj_failures(f"join {wo}"), host.ExitStack() as locks:
        for zone in seen[1]:
            locks.enter_context(host.codeteam_jj.zit_lock(team.repo, f"zone/{zone}"))
        partners, zones, landing_set = _join_view(team, rec)
        if (partners, zones, landing_set) != seen:
            host.die(f"join {wo}: the landing set changed during the join; nothing was rewritten; join again",
                     host.GATE)
        rec["zone_boundary"] = host.zone_boundary(rec, host.git(rec["tree"], "rev-parse", bookmark).stdout.strip())
        before = _partner_status(rec["tree"]) if partners else None

        def join():
            return host.codeteam_jj.join(team.repo, rec["tree"], "@-", bookmark,
                                         lock=lambda _path: host.nullcontext(),
                                         with_=tuple(host.wuji_partner(word) for word in partners))
        try:
            result = join()
            if not (host.pass_stands(team, rec, before, result) or host.g1_stands(team, rec, result)):
                return result
            team.save_wo(rec)
            if host.carry_tool_check(team, rec, row):
                return join()
            _sync_warning(wo, result)
            print(f"moved {wo}: rebased onto {bookmark}; tool-check not carried (own diff changed, or the line naming "
                  "it says why); run tool-check and the request's tests again, then join again")
            host.sys.exit(host.GATE)
        except host.codeteam_jj.JjError as error:
            host.exit_on_paused(f"join {wo}", error)
            answer = error.answer
            if not (isinstance(answer, dict) and answer.get("outcome") == "refused" and "partner" in answer):
                raise
        team.save_wo(rec)
        print(f"refused {wo}: partner {answer['partner']} conflicts in {', '.join(answer.get('files', ()))}; "
              "nothing moved; resolve with the partner, then join again")
        host.sys.exit(host.GATE)


def _partner_status(tree: str) -> dict | None:
    """`ccwuji status` in the request folder (the partner tips G1 ran on); None when it is missing or refused."""
    if not host.Path(tree).is_dir():
        return None
    try:
        return host.codeteam_jj.codeteam_ccwuji(["status"], tree, actor=None)
    except host.codeteam_jj.JjError:
        return None


def _join_view(team: Team, rec: dict) -> tuple[list[str], list[str], tuple | None]:
    """What the join acts on: the request's partners (request_partners); the zones its join rewrites under, sorted
    (its own, its landing set's members' and its partners'); and its landing set (name, members, "named"; or None)."""
    partners = host.request_partners(team, rec["zone"], rec["wo"])
    record = host.zone_set(team, rec["zone"])
    members = [member["zone"] for member in record["members"]] if record else []
    landing_set = (record["name"], record["members"], record.get("named")) if record else None
    return partners, sorted({rec["zone"], *members, *(partner.split("/", 1)[0] for partner in partners)}), landing_set


def _remove_joined_folder(team: Team, rec: dict) -> None:
    """Remove a joined request's folder and retire its record (removed_by "join"). A failed removal prints `kept
    <wo>: <reason>` and leaves the record live with "joined" for zit's remove_joined; the join stands either way."""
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
    """Print one stderr line when the zone folder sync after the join failed (its lines joined by "; "); say so."""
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
