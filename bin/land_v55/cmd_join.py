from __future__ import annotations

host: object

SYNC_FAILED = 4


def cmd_join(team, a):
    """Join checked work under the zone locks (SPEC v5.5 §5 and §17). Retire a verified join even if sync fails (4).
    Keep the folder on a non-join (1), conflict or pause (2), or move or gate refusal (3). A partnered request
    records Wuji's merge base; an unpartnered clean move records the locked zone tip as base."""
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
    """Recheck the set under sorted ZIT locks and verify each join, including the one retry after carrying G1.
    A non-join saves the record without a joined marker and exits 1 before any folder removal. Every move,
    conflicts included, counts in rec["rebases"]; a solo ccjin join reads unit status and rebase_touch first."""
    wo, bookmark = rec["wo"], rec["bookmark"]
    seen = _join_view(team, rec)
    with host.jj_failures(f"join {wo}"), host.ExitStack() as locks:
        for zone in seen[1]:
            locks.enter_context(host.codeteam_jj.zit_lock(team.repo, f"zone/{zone}"))
        partners, zones, landing_set = _join_view(team, rec)
        if (partners, zones, landing_set) != seen:
            host.die(f"join {wo}: the landing set changed during the join; nothing was rewritten; join again",
                     host.GATE)
        zone_before = host.git(rec["tree"], "rev-parse", bookmark).stdout.strip()
        rec["zone_boundary"] = host.zone_boundary(rec, zone_before)
        before = _partner_status(rec["tree"]) if partners else None
        touched = before_g1 = None
        if not partners and host.runs_ccjin(team):
            before_g1 = host.ccjin_unit_status(team, rec["tree"])
            touched = host.rebase_touch(rec["tree"], zone_before)

        def join():
            tree = rec["tree"]
            tip = host.git(tree, "rev-parse", "HEAD").stdout.strip()
            try:
                answer = host.codeteam_jj.join(team.repo, tree, "@-", bookmark,
                                               lock=lambda _path: host.nullcontext(),
                                               with_=tuple(host.wuji_partner(word) for word in partners),
                                               **host.join_base(rec.get("base")))
            finally:
                if partners and (base := host.wuji_base(tree)):
                    rec["base"] = rec["zone_boundary"] = base
            if answer.status in ("moved", "conflicted"):
                rec["rebases"] = rec.get("rebases", 0) + 1
            if not partners and answer.status == "moved" and not answer.conflicts:
                rec["base"] = zone_before
            if host.not_joined(answer, tree, bookmark, zone_before, tip):
                rec.pop("joined", None)
                team.save_wo(rec)
                print(f"not-joined {wo}: {bookmark} stayed at {zone_before}; tip {tip}; kept folder {tree}")
                host.sys.exit(1)
            return answer

        try:
            result = join()
            if not (host.pass_stands(team, rec, before, result)
                    or host.g1_stands(team, rec, result, touched, before_g1)):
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
    """Resolved safe partners, sorted lock zones and set identity for comparison under the locks."""
    partners = host.request_partners(team, rec["zone"], rec["wo"])
    record = host.zone_set(team, rec["zone"])
    if record:
        partners = host.set_partners(team, rec["zone"], record["members"], partners, joining=True)
    members = [member["zone"] for member in record["members"]] if record else []
    landing_set = (record["name"], record["members"], record.get("named")) if record else None
    return partners, sorted({rec["zone"], *members, *(partner.split("/", 1)[0] for partner in partners)}), landing_set


def _remove_joined_folder(team: Team, rec: dict) -> None:
    """Remove a joined request's folder and retire its record (removed_by "join"). A failed removal prints `kept
    <wo>: <reason>` and leaves the record live with "joined" for zit's remove_joined; the join stands either way."""
    try:
        host.remove_request_tree(team, rec)
    except (host.codeteam_jj.JjError, OSError) as e:
        reason = str(e)
    except SystemExit:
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
