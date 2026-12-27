from __future__ import annotations

import sys
from contextlib import ExitStack, nullcontext
from pathlib import Path

from dan.landing.checks.proof import request_gate
from dan.landing.checks.stale_chain import stale_chain
from dan.landing.folders.behind_zone import behind_zone
from dan.landing.folders.changes import uncommitted
from dan.landing.folders.checks import carry_tool_check, request_tool_check, require_tool_check
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.join_conflict import JoinConflict
from dan.landing.folders.join_view import join_view
from dan.landing.folders.joined_line import joined_line
from dan.landing.folders.moved_advice import moved_advice
from dan.landing.folders.rebase import pass_stands
from dan.landing.folders.missing_partner_sides import missing_partner_sides
from dan.landing.folders.names_request import names_request
from dan.landing.folders.save_push_checkpoint import NOT_PUSHED, save_push_checkpoint
from dan.landing.folders.set_lock import set_lock
from dan.landing.folders.waiting_members import waiting_members
from dan.landing.folders.wuji_partners import wuji_partners
from dan.manifest.reader import runs_ccjin
from dan.landing.shared.commands import CONFLICT, GATE, die, git, now
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

SYNC_FAILED = 4
_SET_CHANGED = "the landing set changed before the join took its lock; nothing moved; join again"


def cmd_join(ports: LandingPorts, team, a):
    """Join checked work under the zone locks (SPEC v5.5 §5 and §17); the request folder stays after the join.
    Exit 1: non-join, 2: conflict or pause, 3: move, gate refusal, stale set chain or unreadable member pin,
    4: joined, sync failed, 7: not pushed."""
    require_v55(ports, "join", team)
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        die(ports, f"{a.wo} is not a request folder")
    ports.git_history.prune_worktrees(str(team.repo))
    if dirty := uncommitted(ports, rec, except_records=not runs_ccjin(team)):
        die(ports, f"join {a.wo}: uncommitted changes in {rec['tree']}; commit them (ccwuji save) first\n{dirty[:800]}")
    record = ports.zone_set(team, rec["zone"])
    name = record["name"] if record else None
    with set_lock(ports, team, name):
        if text := _stale_set(ports, team, rec, name):
            print(f"refused {a.wo}: {text}")
            sys.exit(GATE)
        if save_push_checkpoint(ports, team, rec, "join") == NOT_PUSHED:
            sys.exit(NOT_PUSHED)
        rebase_only = False
        off_sides = []
        if missing := missing_partner_sides(ports, team, rec):
            off_sides = [] if behind_zone(ports, rec) else missing
            row = None
        elif behind_zone(ports, rec):
            row = request_tool_check(ports, team, rec)
            rebase_only = row is None
        else:
            row = require_tool_check(ports, team, rec)
        bookmark = rec["bookmark"]
        result, partner_rows = _join_under_locks(ports, team, rec, row, rebase_only, name)
        if result.status == "joined":
            rec["joined"] = now(ports)
        team.save_wo(rec)
        moved_cleanly = result.status == "moved" and not result.conflicts
        carried = moved_cleanly and not rebase_only and carry_tool_check(ports, team, rec, row)
    if result.status == "joined":
        print(joined_line(a.wo, bookmark, partner_rows))
        if _sync_warning(a.wo, result):
            sys.exit(SYNC_FAILED)
        return
    _sync_warning(a.wo, result)
    if off_sides and result.status == "conflicted":
        print(f"refused {a.wo}: partner {', '.join(off_sides)} conflicts and {rec['tree']} is off its side; "
              "nothing moved; resolve with the partner, then join again")
        sys.exit(GATE)
    if moved_cleanly:
        if rebase_only:
            print(f"moved {a.wo}: rebased onto {bookmark}; "
                  + moved_advice(ports, team, rec, "run tool-check and join again", row))
            sys.exit(GATE)
        advice = "run the request's tests again, then join again"
        print(f"moved {a.wo}: rebased onto {bookmark}; "
              + (f"tool-check carried; {advice}" if carried else moved_advice(ports, team, rec, advice, row)))
        sys.exit(GATE)
    _conflicted(ports, f"moved {a.wo}: rebased onto {bookmark} with conflicts; resolve, test, join again"
                if result.status == "moved" else f"conflicted {a.wo}: resolve, test, join again", result.conflicts)


def _stale_set(ports: LandingPorts, team: Team, rec: dict, name: str | None) -> str:
    record = ports.zone_set(team, rec["zone"])
    if (record["name"] if record else None) != name:
        return _SET_CHANGED
    members = waiting_members(record["members"]) if record else []
    if not names_request(members, rec["zone"], rec["wo"]):
        return ""
    try:
        return stale_chain(ports, team, record["name"], members, upto=rec["wo"])
    except RuntimeError as error:
        return f"{error}; nothing moved"


def _join_under_locks(ports: LandingPorts, team: Team, rec: dict, row: dict | None,
                      rebase_only: bool, name: str | None):
    wo, bookmark = rec["wo"], rec["bookmark"]
    seen = join_view(ports, team, rec)
    with jj_failures(ports, f"join {wo}"), ExitStack() as locks:
        for zone in seen[1]:
            locks.enter_context(ports.history.zit_lock(team.repo, f"zone/{zone}"))
        record = ports.zone_set(team, rec["zone"])
        if (record["name"] if record else None) != name:
            print(f"refused {wo}: {_SET_CHANGED}")
            sys.exit(GATE)
        partners, zones, landing_set = join_view(ports, team, rec)
        if (partners, zones, landing_set) != seen:
            die(ports, f"join {wo}: the landing set changed during the join; nothing was rewritten; join again",
                     GATE)
        zone_before = git(ports, rec["tree"], "rev-parse", bookmark).stdout.strip()
        current = jin2(team.m)
        missing_base = f"not-joined {wo}: ccwuji status gave no request merge base"
        proof_base = ports.wuji_base(rec["tree"]) if current and partners else zone_before
        if current and partners and not proof_base:
            die(ports, missing_base, GATE)
        rebase_first = behind_zone(ports, rec)
        if rebase_only and not rebase_first:
            row, rebase_only = require_tool_check(ports, team, rec), False
        if not rebase_first:
            rec["zone_boundary"] = zone_boundary(ports, rec, zone_before)
            if current:
                request_gate(ports, team, rec, proof_base)
        before = _partner_status(ports, rec["tree"]) if partners and not current else None
        if row is None and (before is not None or (current and partners and not rebase_only)):
            row = request_tool_check(ports, team, rec)

        def join():
            tree = rec["tree"]
            tip = git(ports, tree, "rev-parse", "HEAD").stdout.strip()
            try:
                answer = ports.history.join(team.repo, tree, "@-", bookmark,
                                            lock=lambda _path: nullcontext(),
                                            with_=tuple(ports.wuji_partner(word) for word in partners),
                                            **ports.join_base(rec.get("base")))
            finally:
                base = ports.wuji_base(tree) if partners else None
                if base:
                    rec["base"] = base
                    if not rebase_first:
                        rec["zone_boundary"] = base
            if current and partners and answer.status == "moved" and not base:
                die(ports, missing_base, GATE)
            if answer.status in ("moved", "conflicted"):
                rec["rebases"] = rec.get("rebases", 0) + 1
            if not partners and answer.status == "moved" and not answer.conflicts:
                rec["base"] = zone_before
            if cause := ports.not_joined(answer, tree, bookmark, zone_before, tip):
                rec.pop("joined", None)
                rec.pop("joined_tip", None)
                team.save_wo(rec)
                print(f"not-joined {wo}: {cause}; ccwuji status {answer.status}, conflicts {answer.conflicts}"
                      + (f", warning {answer.warning}" if answer.warning else "")
                      + f"; kept folder {tree}")
                sys.exit(1)
            if answer.status == "joined":
                rec["joined_tip"] = git(ports, tree, "rev-parse", bookmark).stdout.strip()
                return answer, wuji_partners(ports, tree) if partners else []
            return answer, []

        try:
            result, partner_rows = join()
            if current:
                for attempt in range(2):
                    if result.status != "moved" or result.conflicts:
                        break
                    if rebase_first:
                        rec["zone_boundary"] = zone_before
                        rebase_first = False
                    team.save_wo(rec)
                    if rebase_only:
                        break
                    carried = carry_tool_check(ports, team, rec, row)
                    tip = rec["base"] if partners else git(ports, rec["tree"], "rev-parse", bookmark).stdout.strip()
                    request_gate(ports, team, rec, tip)
                    team.save_wo(rec)
                    if attempt or not carried:
                        break
                    result, partner_rows = join()
                return result, partner_rows
            if rebase_first:
                rec["zone_boundary"] = zone_before
                rebase_first = False
            if rebase_only or not pass_stands(ports, team, rec, before, result):
                return result, partner_rows
            team.save_wo(rec)
            if carry_tool_check(ports, team, rec, row):
                return join()
            _sync_warning(wo, result)
            print(f"moved {wo}: rebased onto {bookmark}; " + moved_advice(
                ports, team, rec, "tool-check not carried (own diff changed, or the line naming it says why); "
                "run tool-check and the request's tests again, then join again", row))
            sys.exit(GATE)
        except JjError as error:
            ports.exit_on_paused(f"join {wo}", error)
            answer = error.answer
            if not (isinstance(answer, dict) and answer.get("outcome") == "refused" and "partner" in answer):
                raise
        team.save_wo(rec)
        print(f"refused {wo}: partner {answer['partner']} conflicts in {', '.join(answer.get('files', ()))}; "
              "nothing moved; resolve with the partner, then join again")
        sys.exit(GATE)


def _partner_status(ports: LandingPorts, tree: str) -> dict | None:
    """`ccwuji status` in the request folder (the partner tips G1 ran on); None when it is missing or refused."""
    if not ports.files.is_dir(Path(tree)):
        return None
    try:
        return ports.history.wuji.status(tree)
    except JjError:
        return None


def _sync_warning(wo: str, result) -> bool:
    """Print one stderr line when the zone folder sync after the join failed (its lines joined by "; "); say so."""
    warning = getattr(result, "warning", None)
    if not warning:
        return False
    detail = "; ".join(line.strip() for line in warning.splitlines() if line.strip())
    print(f"{wo}: zone folder sync failed: {detail}", file=sys.stderr)
    return True


def _conflicted(ports: LandingPorts, heading: str, conflicts: dict) -> None:
    """Print the heading and each conflicted commit with its paths, then exit 2."""
    print(heading)
    for commit, paths in conflicts.items():
        print(f"  {commit} {', '.join(paths)}")
    raise JoinConflict(CONFLICT)


def zone_boundary(ports: LandingPorts, rec: dict, zone: str) -> str:
    """The zone commit a request's own commits sit on, to record as zone_boundary. Only a join moves the zone onto a
    request's commits, so a request never joined (no "joined" in rec) has none of its own on the zone: a zone commit
    under its folder is another request's, or a squash carrying this request's changes, never one of its own commits,
    and the answer is zone. For a joined request (a folder kept after its join and joined again), its own commits are
    those after the recorded boundary (zone_boundary, else base) up to the folder's HEAD, less the history of any
    partner commits merge_parents[1:] names. The recorded boundary is kept when zone, the zone commit read under the
    ZIT lock, is one of the request's own commits, or when the request has own commits and every one of them is
    already on the zone (its work landed, perhaps under another request's). Otherwise, or with no boundary recorded,
    zone: the request has work not on the zone and is (re)based onto zone, so commits other requests landed beneath
    it are not counted as its own."""
    boundary = rec.get("zone_boundary") or rec.get("base")
    if "joined" not in rec or not boundary:
        return zone
    tree, partners = rec["tree"], rec.get("merge_parents", [])[1:]

    def own(*past: str) -> list[str]:
        return git(ports, tree, "rev-list", "HEAD", "--not", boundary, *partners, *past).stdout.split()

    # own(zone): the own commits that are not ancestors of zone.
    if zone in own() or (own() and not own(zone)):
        return boundary
    return zone
