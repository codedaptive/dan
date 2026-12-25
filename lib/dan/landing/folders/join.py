from __future__ import annotations

import sys
from contextlib import ExitStack, nullcontext
from pathlib import Path

from dan.landing.checks.proof import request_gate
from dan.landing.folders.changes import uncommitted
from dan.landing.folders.checks import carry_tool_check, require_tool_check
from dan.landing.folders.guards import jj_failures, require_landing
from dan.landing.folders.join_state import JoinState
from dan.landing.folders.rebase import pass_stands
from dan.manifest.reader import runs_ccjin
from dan.landing.shared.commands import CONFLICT, GATE, die, git, now
from dan.landing.shared.findings import hold_security_findings, raise_security_findings, security_findings
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

SYNC_FAILED = 4


def cmd_join(ports: LandingPorts, team, a):
    """Join checked work under the zone locks (SPEC v5.5 §5 and §17). The joined folder and its live record stay
    until the zone commit holding them lands on the remote (§30); its security findings are held for the zone's next
    publish and raised here.
    Exit 1: non-join, 2: conflict or pause, 3: move or gate refusal, 4: joined, sync failed."""
    require_landing(ports, "join", team)
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        die(ports, f"{a.wo} is not a request folder")
    if dirty := uncommitted(ports, rec, except_records=not runs_ccjin(team)):
        die(ports, f"join {a.wo}: uncommitted changes in {rec['tree']}; commit them (ccwuji save) first\n{dirty[:800]}")
    row = require_tool_check(ports, team, rec)
    bookmark = rec["bookmark"]
    result = _join_under_locks(ports, team, rec, row)
    if result.status == "joined":
        findings, states = _save_joined(ports, team, rec)
        print(f"joined {a.wo}: {bookmark}")
        raise_security_findings(team, rec, findings, states)
        if _sync_warning(a.wo, result):
            sys.exit(SYNC_FAILED)
        return
    team.save_wo(rec)
    _sync_warning(a.wo, result)
    if result.status == "moved" and not result.conflicts:
        carry_tool_check(ports, team, rec, row)
        print(f"moved {a.wo}: rebased onto {bookmark}; run the request's tests again, then join again")
        sys.exit(GATE)
    _conflicted(ports, f"moved {a.wo}: rebased onto {bookmark} with conflicts; resolve, test, join again"
                if result.status == "moved" else f"conflicted {a.wo}: resolve, test, join again", result.conflicts)


def _save_joined(ports: LandingPorts, team: Team, rec: dict) -> tuple[list[dict], list[str]]:
    """Save the record as joined, holding the folder's security findings unless an earlier join held them; a save that
    raises takes them back. Returns the findings held and the hold's sentence on each. Findings that cannot be read are
    one stderr line and leave the record without "findings_held", so the folder's removal reads them again."""
    rec["joined"] = now(ports)
    findings = []
    if "findings_held" not in rec:
        try:
            findings = security_findings(ports, Path(rec["tree"]))
            rec["findings_held"] = now(ports)
        except Exception as error:
            print(f"{rec['wo']}: joined, but its security findings cannot be read: {error}; its removal reads them again",
                  file=sys.stderr)
    with hold_security_findings(ports, team, rec, findings) as states:
        team.save_wo(rec)
    return findings, states


def _join_under_locks(ports: LandingPorts, team: Team, rec: dict, row: dict):
    wo, bookmark = rec["wo"], rec["bookmark"]
    seen = _join_view(ports, team, rec)
    with jj_failures(ports, f"join {wo}"), ExitStack() as locks:
        partners = _lock_partners(ports, team, rec, locks, seen, wo)
        state, current = _prepare_join(ports, team, rec, wo, bookmark, partners)
        before = _partner_status(ports, rec["tree"]) if partners and not current else None
        try:
            if current:
                return _join_with_proof(ports, team, rec, row, state)
            return _join_with_pass(ports, team, rec, row, state, before)
        except JjError as error:
            ports.exit_on_paused(f"join {wo}", error)
            answer = error.answer
            if not (isinstance(answer, dict) and answer.get("outcome") == "refused" and "partner" in answer):
                raise
        team.save_wo(rec)
        print(f"refused {wo}: partner {answer['partner']} conflicts in {', '.join(answer.get('files', ()))}; "
              "nothing moved; resolve with the partner, then join again")
        sys.exit(GATE)


def _lock_partners(
    ports: LandingPorts, team: Team, rec: dict, locks: ExitStack,
    seen: tuple[list[str], list[str], tuple | None], wo: str,
) -> list[str]:
    for zone in seen[1]:
        locks.enter_context(ports.history.zit_lock(team.repo, f"zone/{zone}"))
    partners, zones, landing_set = _join_view(ports, team, rec)
    if (partners, zones, landing_set) != seen:
        die(ports, f"join {wo}: the landing set changed during the join; nothing was rewritten; join again", GATE)
    return partners


def _prepare_join(
    ports: LandingPorts, team: Team, rec: dict, wo: str, bookmark: str, partners: list[str],
) -> tuple[JoinState, bool]:
    zone_before = git(ports, rec["tree"], "rev-parse", bookmark).stdout.strip()
    current = jin2(team.m)
    rebase_first = current and git(
        ports, rec["tree"], "merge-base", "--is-ancestor", zone_before, "HEAD", check=False
    ).returncode != 0
    if not rebase_first:
        rec["zone_boundary"] = zone_boundary(ports, rec, zone_before)
        if current:
            request_gate(ports, team, rec, zone_before)
    return JoinState(wo, bookmark, partners, zone_before, rebase_first), current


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
            if not state.rebase_first:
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
    result = _join_once(ports, team, rec, state)
    for attempt in range(2):
        if result.status != "moved" or result.conflicts:
            break
        if state.rebase_first:
            rec["zone_boundary"] = state.zone_before
            state.rebase_first = False
        team.save_wo(rec)
        tip = git(ports, rec["tree"], "rev-parse", state.bookmark).stdout.strip()
        request_gate(ports, team, rec, tip)
        team.save_wo(rec)
        if attempt or not carry_tool_check(ports, team, rec, row):
            break
        result = _join_once(ports, team, rec, state)
    return result


def _join_with_pass(ports: LandingPorts, team: Team, rec: dict, row: dict, state: JoinState, before: dict | None):
    result = _join_once(ports, team, rec, state)
    if not pass_stands(ports, team, rec, before, result):
        return result
    team.save_wo(rec)
    if carry_tool_check(ports, team, rec, row):
        return _join_once(ports, team, rec, state)
    _sync_warning(state.wo, result)
    print(f"moved {state.wo}: rebased onto {state.bookmark}; tool-check not carried (own diff changed, or the line "
          "naming it says why); run tool-check and the request's tests again, then join again")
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
