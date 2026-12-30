from __future__ import annotations

import sys
from functools import partial
from pathlib import Path

from dan.landing.checks.proof import request_gate
from dan.landing.folders.behind_zone import behind_zone
from dan.landing.folders.carry_and_rejoin import carry_and_rejoin
from dan.landing.folders.changes import uncommitted
from dan.landing.folders.checks import carry_tool_check, passing_tool_check, require_tool_check
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.join_and_record_base import join_and_record_base
from dan.landing.folders.join_conflict import JoinConflict
from dan.landing.folders.join_rewritten_replay import join_rewritten_replay
from dan.landing.folders.producer_zones import producer_zones
from dan.landing.folders.rebase import pass_stands
from dan.landing.folders.replay_rewritten_partners import replay_rewritten_partners
from dan.landing.folders.rewritten_join import RewrittenJoin
from dan.landing.folders.rewritten_replay import RewrittenReplay
from dan.landing.folders.save_push_checkpoint import NOT_PUSHED, save_push_checkpoint
from dan.manifest.reader import runs_ccjin
from dan.landing.shared.commands import CONFLICT, GATE, die, git, now
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

SYNC_FAILED = 4


def cmd_join(ports: LandingPorts, team, a):
    """Join checked work under the zone's ZIT lock (SPEC v5.5 §5 and §17); the request folder stays after the join.
    Exit 1: non-join, 2: conflict or pause, 3: move or gate refusal, 4: joined, sync failed, 7: not pushed."""
    require_v55(ports, "join", team)
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        die(ports, f"{a.wo} is not a request folder")
    ports.git_history.prune_worktrees(str(team.repo))
    if dirty := uncommitted(ports, rec, except_records=not runs_ccjin(team)):
        die(ports, f"join {a.wo}: uncommitted changes in {rec['tree']}; commit them (ccwuji save) first\n{dirty[:800]}")
    if RewrittenJoin.already_joined(ports, rec):
        print(f"joined {a.wo}: {rec['bookmark']}")
        return
    if save_push_checkpoint(ports, team, rec, "join") == NOT_PUSHED:
        sys.exit(NOT_PUSHED)
    RewrittenReplay.verify_pinned(ports, team, rec)
    rebase_only = False
    if behind_zone(ports, rec):
        row = passing_tool_check(ports, team, rec)
        rebase_only = row is None
    else:
        row = require_tool_check(ports, team, rec)
    bookmark = rec["bookmark"]
    result = _join_under_lock(ports, team, rec, row, rebase_only)
    if result.status == "joined":
        rec["joined"] = now(ports)
    team.save_wo(rec)
    moved_cleanly = result.status == "moved" and not result.conflicts
    carried = moved_cleanly and not rebase_only and carry_tool_check(ports, team, rec, row)
    if result.status == "joined":
        print(f"joined {a.wo}: {bookmark}")
        if _sync_warning(a.wo, result):
            sys.exit(SYNC_FAILED)
        return
    _sync_warning(a.wo, result)
    if moved_cleanly:
        if rebase_only:
            print(f"moved {a.wo}: rebased onto {bookmark}; run tool-check and join again")
            sys.exit(GATE)
        advice = "run the request's tests again, then join again"
        print(f"moved {a.wo}: rebased onto {bookmark}; "
              + (f"tool-check carried; {advice}" if carried else advice))
        sys.exit(GATE)
    _conflicted(ports, f"moved {a.wo}: rebased onto {bookmark} with conflicts; resolve, test, join again"
                if result.status == "moved" else f"conflicted {a.wo}: resolve, test, join again", result.conflicts)


def _join_under_lock(ports: LandingPorts, team: Team, rec: dict, row: dict | None, rebase_only: bool):
    wo, bookmark = rec["wo"], rec["bookmark"]
    producers = set(producer_zones(ports, rec).values())
    consumer = bool(producers)
    with jj_failures(ports, f"join {wo}"), ports.history.zit_lock(team.repo, f"zone/{rec['zone']}"):
        zone_before = git(ports, rec["tree"], "rev-parse", bookmark).stdout.strip()
        current = jin2(team.m)
        missing_base = f"not-joined {wo}: ccwuji status gave no request merge base"
        proof_base = ports.wuji_base(rec["tree"]) if current and consumer else zone_before
        if current and consumer and not proof_base:
            die(ports, missing_base, GATE)
        rebase_first = behind_zone(ports, rec)
        if rebase_only and not rebase_first:
            row, rebase_only = require_tool_check(ports, team, rec), False
        status = _producer_status(ports, rec["tree"]) if consumer else None
        replay = replay_rewritten_partners(ports, team, rec, zone_before, status, producers)
        if not rebase_first:
            if not replay:
                rec["zone_boundary"] = zone_boundary(ports, rec, zone_before)
            if current:
                request_gate(ports, team, rec, proof_base)
        before = None if current else status
        if row is None and (before is not None or (current and consumer and not rebase_only)):
            row = passing_tool_check(ports, team, rec)

        pending = replay

        def join():
            nonlocal pending
            tree = rec["tree"]
            tip = git(ports, tree, "rev-parse", "HEAD").stdout.strip()
            answer = join_rewritten_replay(ports, team, rec, pending, bookmark, partial(
                join_and_record_base, ports, team, rec, consumer, rebase_first,
                missing_base if current and consumer else None))
            pending = None
            if answer.status in ("moved", "conflicted"):
                rec["rebases"] = rec.get("rebases", 0) + 1
            if not consumer and answer.status == "moved" and not answer.conflicts:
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
                RewrittenJoin.stamp(ports, rec, answer.warning)
            return answer

        try:
            result = join()
            rewritten = replay is not None and result.status == "moved" and not result.conflicts
            if current and not rewritten:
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
                    tip = rec["base"] if consumer else git(ports, rec["tree"], "rev-parse", bookmark).stdout.strip()
                    request_gate(ports, team, rec, tip)
                    team.save_wo(rec)
                    if attempt or not carried:
                        break
                    result = join()
                return result
            if not rewritten:
                if rebase_first:
                    rec["zone_boundary"] = zone_before
                    rebase_first = False
                if rebase_only or not pass_stands(ports, team, rec, before, result):
                    return result
            team.save_wo(rec)
            result, stands = carry_and_rejoin(
                ports, team, rec, row, replay if rewritten else None, current, result, join
            )
            if stands:
                return result
            _sync_warning(wo, result)
            print(f"moved {wo}: rebased onto {bookmark}; tool-check not carried (own diff changed, or the line "
                  "naming it says why); run tool-check and the request's tests again, then join again")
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


def _producer_status(ports: LandingPorts, tree: str) -> dict | None:
    """`ccwuji status` in the request folder (the producer tips G1 ran on); None when it is missing or refused."""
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
