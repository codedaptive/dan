from __future__ import annotations

import sys
from contextlib import ExitStack, nullcontext
from pathlib import Path

from dan.landing.checks.proof import request_gate
from dan.landing.features.producer_partners import producer_partners
from dan.landing.features.record_join import record_join
from dan.landing.features.require_producers import require_producers
from dan.landing.features.store import FeatureStore
from dan.landing.folders.changes import uncommitted
from dan.landing.folders.check_retake import check_retake
from dan.landing.folders.checks import carry_tool_check, require_tool_check
from dan.landing.folders.guards import jj_failures, require_landing
from dan.landing.folders.join_save import save_joined
from dan.landing.folders.join_state import JoinState
from dan.landing.folders.kept_moving import kept_moving
from dan.landing.folders.rebase import pass_stands
from dan.landing.folders.rebase_touches_inputs import rebase_touches_inputs
from dan.landing.folders.release_consumer import release_consumer
from dan.landing.folders.retake_partner import retake_partner
from dan.landing.folders.sync_warning import sync_warning
from dan.landing.moves.change_lock import change_lock
from dan.manifest.reader import runs_ccjin
from dan.landing.shared.commands import CONFLICT, GATE, die, git
from dan.landing.shared.findings import raise_security_findings
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.timefmt.stamp import Stamp, stamp

SYNC_FAILED = 4
JOIN_TRIES = 4


def cmd_join(ports: LandingPorts, team, a):
    """Join checked work under the zones' change locks (SPEC v5.5 §5 and §17). The joined folder and its live record
    stay
    until the zone commit holding them lands on the remote (§30); its security findings are held for the zone's next
    publish and raised here.
    Exit 1: non-join, 2: conflict or pause, 3: move or gate refusal, 4: joined, sync failed, 5: refused, 7: zone kept moving."""
    require_landing(ports, "join", team)
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        die(ports, f"{a.wo} is not a request folder")
    rec.pop("unresolved", None)
    rec.pop("selection_incomplete", None)
    for line in rec.get("partner_advisories", []):
        ports.emit(f"join {a.wo}: {line}", file=ports.stderr())
    if dirty := uncommitted(ports, rec, except_records=not runs_ccjin(team)):
        die(ports, f"join {a.wo}: uncommitted changes in {rec['tree']}; commit them (ccwuji save) first\n{dirty[:800]}")
    require_producers(ports, team, rec)
    row = require_tool_check(ports, team, rec)
    bookmark = rec["bookmark"]
    result = _join_under_locks(ports, team, rec, row)
    if result.status == "joined":
        findings, states = save_joined(ports, team, rec)
        print(f"joined {a.wo}: {bookmark}")
        raise_security_findings(team, rec, findings, states)
        if sync_warning(a.wo, result):
            sys.exit(SYNC_FAILED)
        return
    team.save_wo(rec)
    sync_warning(a.wo, result)
    if result.status == "moved" and not result.conflicts:
        print(f"moved {a.wo}: rebased onto {bookmark}; run tool-check and the request's tests again, then join again")
        sys.exit(GATE)
    _conflicted(ports, f"moved {a.wo}: rebased onto {bookmark} with conflicts; resolve, test, join again"
                if result.status == "moved" else f"conflicted {a.wo}: resolve, test, join again", result.conflicts)


def _join_under_locks(ports: LandingPorts, team: Team, rec: dict, row: dict):
    wo, bookmark = rec["wo"], rec["bookmark"]
    seen = _join_view(ports, team, rec)
    with jj_failures(ports, f"join {wo}"), ExitStack() as locks:
        partners, revisions = _lock_partners(ports, team, rec, locks, seen, wo)
        try:
            if revisions:
                state = release_consumer(ports, team, rec, row, revisions)
                result = _join_once(ports, team, rec, state)
            else:
                state, current = _prepare_join(ports, team, rec, wo, bookmark, partners, seen[2])
                result = (_join_with_proof(ports, team, rec, row, state) if current
                          else _join_with_pass(ports, team, rec, row, state))
            if result.status == "joined":
                rec.pop("retake", None)
                receipt = {"revision": git(ports, rec["tree"], "rev-parse", bookmark).stdout.strip(),
                           "set": seen[2][0] if seen[2] else None}
                previous = rec.get("join_receipt")
                if not isinstance(previous, dict) or not receipt.items() <= previous.items():
                    if isinstance(previous, dict):
                        rec.setdefault("prior_join_receipts", []).append(previous.copy())
                    rec["join_receipt"] = {**receipt, "at": stamp(ports.clock.now(), Stamp.UTC),
                                           "actor": ports.env.get("CODETEAM_SESSION")}
                    team.save_wo(rec)
                record_join(ports, team, rec, revisions)
            return result
        except JjError as error:
            ports.exit_on_paused(f"join {wo}", error)
            match error.answer:
                case {"outcome": "refused", "partner": partner} as answer:
                    team.save_wo(rec)
                    print(f"refused {wo}: partner {partner} conflicts in {', '.join(answer.get('files', ()))}; "
                          "nothing moved; resolve with the partner, then join again")
                    sys.exit(GATE)
                case _:
                    raise


def _lock_partners(
    ports: LandingPorts, team: Team, rec: dict, locks: ExitStack,
    seen: tuple[list[str], list[str], tuple | None], wo: str,
) -> tuple[list[str], dict[str, str]]:
    for zone in seen[1]:
        locks.enter_context(change_lock(ports, team, zone))
    partners, zones, landing_set = _join_view(ports, team, rec)
    if (partners, zones, landing_set) != seen:
        die(ports, f"join {wo}: the landing set changed during the join; nothing was rewritten; join again", GATE)
    if "parent" in rec:
        require_producers(ports, team, rec)
        return producer_partners(ports, team, rec, partners)
    return partners, {}


def _prepare_join(
    ports: LandingPorts, team: Team, rec: dict, wo: str, bookmark: str, partners: list[str], landing_set: tuple | None,
) -> tuple[JoinState, bool]:
    current = jin2(team.m)
    before = _partner_status(ports, rec["tree"]) if partners and (landing_set or not current) else None
    retake = (retake_partner(ports, team, rec, partners, before)
              if "retake" in rec or (landing_set and partners) else None)
    zone_before = git(ports, rec["tree"], "rev-parse", bookmark).stdout.strip()
    rebase_first = current and git(
        ports, rec["tree"], "merge-base", "--is-ancestor", zone_before, "HEAD", check=False
    ).returncode != 0
    if retake:
        rec["zone_boundary"] = retake["zone_boundary"] or retake["base"]
    elif not rebase_first:
        rec["zone_boundary"] = zone_boundary(ports, rec, zone_before)
    if current and not rebase_first:
        request_gate(ports, team, rec, zone_before)
    return JoinState(wo, bookmark, partners, zone_before, rebase_first, before, retake), current


def _join_once(ports: LandingPorts, team: Team, rec: dict, state: JoinState):
    tree = rec["tree"]
    tip = git(ports, tree, "rev-parse", "HEAD").stdout.strip()
    try:
        answer = ports.history.join(team.repo, tree, "@-", state.bookmark,
                                    lock=lambda _path: nullcontext(),
                                    with_=tuple(ports.wuji_partner(word) for word in state.partners),
                                    **ports.join_base(rec.get("base")))
    finally:
        if state.partners and (base := ports.wuji_base(tree)):
            rec["base"] = base
            if not (state.rebase_first or state.retake):
                rec["zone_boundary"] = base
    if answer.status in ("moved", "conflicted"):
        rec["rebases"] = rec.get("rebases", 0) + 1
    if not state.partners and answer.status == "moved" and not answer.conflicts:
        rec["base"] = state.zone_before
    if ports.not_joined(answer, tree, state.bookmark, state.zone_before, tip):
        rec.pop("joined", None)
        team.save_wo(rec)
        print(f"not-joined {state.wo}: {state.bookmark} stayed at {state.zone_before}; tip {tip}; kept folder {tree}")
        sys.exit(1)
    return answer


def _join_with_proof(ports: LandingPorts, team: Team, rec: dict, row: dict, state: JoinState):
    for _ in range(JOIN_TRIES):
        result = _join_once(ports, team, rec, state)
        if result.status != "moved" or result.conflicts:
            return result
        if state.retake:
            check_retake(ports, team, rec, state.retake, state.partners)
        elif state.rebase_first:
            rec["zone_boundary"] = state.zone_before
        state.rebase_first = False
        team.save_wo(rec)
        tip = git(ports, rec["tree"], "rev-parse", state.bookmark).stdout.strip()
        request_gate(ports, team, rec, tip)
        team.save_wo(rec)
        if not carry_tool_check(ports, team, rec, row):
            return result
    kept_moving(team, rec, state, result)


def _join_with_pass(ports: LandingPorts, team: Team, rec: dict, row: dict, state: JoinState):
    checked = row.get("commit", "")
    for attempt in range(JOIN_TRIES):
        result = _join_once(ports, team, rec, state)
        if result.status != "moved" or result.conflicts:
            return result
        if state.retake:
            check_retake(ports, team, rec, state.retake, state.partners)
        team.save_wo(rec)
        stands = attempt == 0 and pass_stands(ports, team, rec, state.before, result)
        if not stands and rebase_touches_inputs(ports, team, rec, checked, bool(state.partners)):
            return result
        if not carry_tool_check(ports, team, rec, row):
            team.save_wo(rec)
            sync_warning(state.wo, result)
            print(f"moved {state.wo}: rebased onto {state.bookmark}; tool-check not carried (own diff changed, or the "
                  "line naming it says why); run tool-check and the request's tests again, then join again")
            sys.exit(GATE)
        checked = git(ports, rec["tree"], "rev-parse", "HEAD").stdout.strip()
    kept_moving(team, rec, state, result)


def _partner_status(ports: LandingPorts, tree: str) -> dict | None:
    """`ccwuji status` in the request folder (the partner tips G1 ran on); None when it is missing or refused."""
    if not ports.files.is_dir(Path(tree)):
        return None
    try:
        return ports.history.wuji.status(tree)
    except JjError:
        return None


def _join_view(ports: LandingPorts, team: Team, rec: dict) -> tuple[list[str], list[str], tuple | None]:
    """Resolved safe partners, sorted lock zones and set identity for comparison under the locks. A feature child
    reads only its producers, never a set."""
    feature = "parent" in rec
    partners = (FeatureStore(ports, team).partners(rec["wo"]) if feature
                else ports.request_partners(team, rec["zone"], rec["wo"]))
    record = None if feature else ports.zone_set(team, rec["zone"])
    if record:
        partners = ports.set_partners(team, rec["zone"], record["members"], partners, joining=True)
    members = [member["zone"] for member in record["members"]] if record else []
    landing_set = (record["name"], record["members"], record.get("named")) if record else None
    return partners, sorted({rec["zone"], *members, *(partner.split("/", 1)[0] for partner in partners)}), landing_set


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
    zone's change lock, is one of the request's own commits, or when the request has own commits and every one
    of them is already on the zone (its work landed, perhaps under another request's). Otherwise, or with no boundary
    recorded,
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
