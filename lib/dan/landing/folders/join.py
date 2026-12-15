from __future__ import annotations

import sys
from contextlib import ExitStack, nullcontext
from pathlib import Path

from dan.landing.checks.proof import request_gate
from dan.landing.folders.changes import uncommitted
from dan.landing.folders.checks import carry_tool_check, require_check_inputs, require_tool_check
from dan.landing.folders.cleanup import finish_joined_folder
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.rebase import (
    ccjin_unit_status,
    g1_stands,
    pass_stands,
    rebase_touch,
)
from dan.landing.folders.receipts import carry_receipts
from dan.manifest.reader import runs_ccjin
from dan.landing.shared.commands import CONFLICT, GATE, die, git, now
from dan.manifest.landing import jin2
from dan.model.errors import GitError, JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

SYNC_FAILED = 4


def cmd_join(ports: LandingPorts, team, a):
    """Join checked work under the zone locks (SPEC v5.5 §5 and §17). Retire a verified join even if sync fails (4).
    Keep the folder on a non-join (1), conflict or pause (2), or move or gate refusal (3). A partnered request
    records Wuji's merge base; an unpartnered clean move records the locked zone tip as base."""
    require_v55(ports, "join", team)
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        die(ports, f"{a.wo} is not a request folder")
    with jj_failures(ports, f"join {a.wo}"):
        if not jin2(team.m):
            carry_receipts(ports, team, rec)
    if dirty := uncommitted(ports, rec, except_records=not runs_ccjin(team)):
        die(ports, f"join {a.wo}: uncommitted changes in {rec['tree']}; commit them (ccwuji save) first\n{dirty[:800]}")
    row = require_tool_check(ports, team, rec)
    bookmark = rec["bookmark"]
    result = _join_under_locks(ports, team, rec, row)
    if result.status == "joined":
        rec["joined"] = now(ports)
    team.save_wo(rec)
    if result.status == "joined":
        print(f"joined {a.wo}: {bookmark}")
        finish_joined_folder(ports, team, rec, "join")
        if _sync_warning(a.wo, result):
            sys.exit(SYNC_FAILED)
        return
    _sync_warning(a.wo, result)
    if result.status == "moved" and not result.conflicts:
        carry_tool_check(ports, team, rec, row)
        print(f"moved {a.wo}: rebased onto {bookmark}; run the request's tests again, then join again")
        sys.exit(GATE)
    _conflicted(ports, f"moved {a.wo}: rebased onto {bookmark} with conflicts; resolve, test, join again"
                if result.status == "moved" else f"conflicted {a.wo}: resolve, test, join again", result.conflicts)


def _join_under_locks(ports: LandingPorts, team: Team, rec: dict, row: dict):
    """Recheck the set under sorted ZIT locks and verify each join, including the one retry after carrying G1.
    A non-join saves the record without a joined marker and exits 1 before any folder removal. Every move,
    conflicts included, counts in rec["rebases"]; a solo ccjin join reads unit status and rebase_touch first."""
    wo, bookmark = rec["wo"], rec["bookmark"]
    seen = _join_view(ports, team, rec)
    with jj_failures(ports, f"join {wo}"), ExitStack() as locks:
        for zone in seen[1]:
            locks.enter_context(ports.history.zit_lock(team.repo, f"zone/{zone}"))
        partners, zones, landing_set = _join_view(ports, team, rec)
        if (partners, zones, landing_set) != seen:
            die(ports, f"join {wo}: the landing set changed during the join; nothing was rewritten; join again",
                     GATE)
        zone_before = git(ports, rec["tree"], "rev-parse", bookmark).stdout.strip()
        rec["zone_boundary"] = zone_boundary(ports, rec, zone_before)
        current = jin2(team.m)
        if current:
            request_gate(ports, team, rec, zone_before)
        before = _partner_status(ports, rec["tree"]) if partners and not current else None
        touched = before_g1 = None
        legacy = not current and runs_ccjin(team)
        if legacy:
            before_g1 = ccjin_unit_status(ports, team, rec["tree"])
            if not partners:
                try:
                    touched = rebase_touch(ports, rec["tree"], zone_before)
                except (GitError, OSError, ValueError) as error:
                    die(ports, f"join {wo}: cannot select rebase checks: {error}", GATE)

        def join(*, standing=False):
            if legacy:
                require_check_inputs(ports, team, rec, None if standing else before_g1)
            tree = rec["tree"]
            tip = git(ports, tree, "rev-parse", "HEAD").stdout.strip()
            try:
                answer = ports.history.join(team.repo, tree, "@-", bookmark,
                                            lock=lambda _path: nullcontext(),
                                            with_=tuple(ports.wuji_partner(word) for word in partners),
                                            **ports.join_base(rec.get("base")))
            finally:
                if partners and (base := ports.wuji_base(tree)):
                    rec["base"] = rec["zone_boundary"] = base
            if answer.status in ("moved", "conflicted"):
                rec["rebases"] = rec.get("rebases", 0) + 1
            if not partners and answer.status == "moved" and not answer.conflicts:
                rec["base"] = zone_before
            if ports.not_joined(answer, tree, bookmark, zone_before, tip):
                rec.pop("joined", None)
                team.save_wo(rec)
                print(f"not-joined {wo}: {bookmark} stayed at {zone_before}; tip {tip}; kept folder {tree}")
                sys.exit(1)
            return answer

        try:
            result = join()
            if current:
                for attempt in range(2):
                    if result.status != "moved" or result.conflicts:
                        break
                    team.save_wo(rec)
                    tip = git(ports, rec["tree"], "rev-parse", bookmark).stdout.strip()
                    request_gate(ports, team, rec, tip)
                    team.save_wo(rec)
                    if attempt or not carry_tool_check(ports, team, rec, row):
                        break
                    result = join()
                return result
            if not (pass_stands(ports, team, rec, before, result)
                    or g1_stands(ports, team, rec, result, touched, before_g1)):
                return result
            team.save_wo(rec)
            if carry_tool_check(ports, team, rec, row):
                return join(standing=True)
            _sync_warning(wo, result)
            print(f"moved {wo}: rebased onto {bookmark}; tool-check not carried (own diff changed, or the line naming "
                  "it says why); run tool-check and the request's tests again, then join again")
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


def _join_view(ports: LandingPorts, team: Team, rec: dict) -> tuple[list[str], list[str], tuple | None]:
    """Resolved safe partners, sorted lock zones and set identity for comparison under the locks."""
    partners = ports.request_partners(team, rec["zone"], rec["wo"])
    record = ports.zone_set(team, rec["zone"])
    if record:
        partners = ports.set_partners(team, rec["zone"], record["members"], partners, joining=True)
    members = [member["zone"] for member in record["members"]] if record else []
    landing_set = (record["name"], record["members"], record.get("named")) if record else None
    return partners, sorted({rec["zone"], *members, *(partner.split("/", 1)[0] for partner in partners)}), landing_set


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
    sys.exit(CONFLICT)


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
