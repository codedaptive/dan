from __future__ import annotations

import json
from pathlib import Path

from dan.landing.checks.receipts import work_changes
from dan.landing.landing.workspace import team_env
from dan.landing.reach.paths import touches_zone
from dan.landing.shared.commands import git
from dan.manifest.reader import runs_ccjin
from dan.model.errors import JjError, ProcessError
from dan.model.files import record_text
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def ccjin_unit_status(ports: LandingPorts, team: Team, tree: str) -> dict[str, str]:
    """{check id: verdict} from `ccjin status --level unit --json` run in tree with the team's unit env (SPEC v5.5 §5
    step 2); {} when ccjin is not found, its answer cannot be read, or the answer lists a problem, which proves
    nothing."""
    ccjin = ports.find_tool("ccjin")[0]
    if not ccjin:
        return {}
    try:
        run = ports.receipts.capture(tree, ["status", "--level", "unit", "--json"],
                             env=team_env(ports, team, "unit"), stdin=None)
        answer = json.loads(record_text(run.stdout, "strict"))
    except (ProcessError, ValueError):
        return {}
    if not isinstance(answer, dict) or "error" in answer or answer.get("problems"):
        return {}
    return {check.get("id"): check.get("verdict") for check in answer.get("checks") or [] if isinstance(check, dict)}


def g1_stands(ports: LandingPorts, team: Team, rec: dict, result, touched: list[str] | None = None,
              before: dict[str, str] | None = None) -> bool:
    """A clean solo move owes only checks covering the overlap. G1 owns the original verdicts."""
    if not (runs_ccjin(team) and result.status == "moved" and not result.conflicts):
        return False
    before = before or {}
    if touched == []:
        # Nothing to revalidate, even in a sparse request with no repository-wide unit receipts.
        after, untouched = before, set(before)
    else:
        after = ccjin_unit_status(ports, team, rec["tree"])
        if not after:
            return False
        untouched = _untouched(ports, rec["tree"], touched) if touched else set()
    stands = True
    for check, verdict in after.items():
        if verdict == "proven" or (check in untouched and before.get(check) == "proven"):
            print(f"receipt stands: {check}")
        elif check not in untouched:
            print(f"runs again: {check}")
            stands = False
    return stands


def _untouched(ports: LandingPorts, tree: str, touched: list[str]) -> set[str]:
    ccjin = ports.find_tool("ccjin")[0]
    if not ccjin:
        return set()
    checks = ports.ccjin_answer(ccjin, ["checks", "--json"], Path(tree), dict(ports.env))
    return {check["id"] for check in checks or []
            if isinstance(check, dict) and check.get("id") and isinstance(check.get("covers"), list)
            and not ports.in_cover(check["covers"], touched)}


def rebase_touch(ports: LandingPorts, tree: str, zone_tip: str) -> list[str]:
    """Intersect both sides' work and affected tests (the changed files alone when Ting cannot answer). An empty
    side proves no overlap without Ting."""
    bases = ports.git_history.merge_bases(tree, "HEAD", zone_tip, first=True)
    if not bases:
        raise ValueError(f"no common base for HEAD and {zone_tip}")
    old = bases[0]
    if old == zone_tip:
        return []
    zone = work_changes(ports, tree, old, zone_tip)
    if not zone:
        return []
    request = work_changes(ports, tree, old, "HEAD")
    if not request:
        return []
    ting = ports.find_tool("ccting")[0]
    try:
        if not ting:
            raise ValueError("ccting not found")
        return sorted(_reach(ports, ting, tree, zone) & _reach(ports, ting, tree, request))
    except ValueError as error:
        # Rule 19 is the files both sides changed; Ting's reach only widens it. A folder Ting has not indexed
        # (request folders usually) still gets rule 19, never a rerun of every check.
        print(f"rebase checks from changed files only: {error}")
        return sorted(set(zone) & set(request))


def _reach(ports: LandingPorts, ting: str, tree: str, files: list[str]) -> set[str]:
    try:
        run = ports.proc.run([ting, "affected", "-j", "-p", tree, *files],
                             cwd=tree, stdin=None)
        answer = json.loads(record_text(run.stdout, "strict"))
    except (ProcessError, ValueError) as error:
        raise ValueError(f"ccting affected failed in {tree}: {error}") from error
    if run.returncode or not isinstance(answer, dict) or not isinstance(answer.get("affectedTests"), list):
        raise ValueError(f"ccting affected gave no usable answer in {tree} (exit {run.returncode})")
    reasons = (answer.get("completeness") or {}).get("reasons") or []
    for reason in reasons:
        if isinstance(reason, dict) and reason.get("kind") == "incomplete-index":
            raise ValueError(f"Ting must complete its index in {tree}")
        if isinstance(reason, dict) and reason.get("kind") == "unresolved":
            raise ValueError(f"the owning lane must resolve calls in Ting's project config for {', '.join(files)}")
    paths = set(files)
    for entry in answer["affectedTests"]:
        if isinstance(entry, dict):
            entry = entry.get("file") or entry.get("path")
        if not isinstance(entry, str):
            raise ValueError(f"invalid affected test from ccting in {tree}")
        paths.add(entry)
    return paths


def pass_stands(ports: LandingPorts, team: Team, rec: dict, before: dict | None, result) -> bool:
    """Whether the request's G1 pass stands after ccwuji join answered moved (SPEC v5.5 §17 step 3, "A pass stands"):
    `before` is `ccwuji status` read in the request folder before the join (None when it was not read), whose partner
    tips are what G1 ran on. It stands when the join moved with no conflicts, the zone itself had not moved, at least
    one partner's tip moved (partners matched by zone and request against `ccwuji status` read again, on the new
    merge), and no moved partner's commits change a file in the member zone's scope directories (team.zones, by
    touches_zone). A ccwuji refusal on the second read means it does not stand."""
    if before is None or before.get("zone_moved") or result.status != "moved" or result.conflicts:
        return False
    try:
        after = ports.history.wuji.status(rec["tree"])
    except JjError:
        return False
    ran_on = {(p["zone"], p.get("request")): p["tip"] for p in before.get("partners", ())}
    moves = [(ran_on[key], p["tip"]) for p in after.get("partners", ())
             if ran_on.get(key := (p["zone"], p.get("request")), p["tip"]) != p["tip"]]
    return bool(moves) and not any(
        touches_zone(team.zones, git(ports, rec["tree"], "diff", "--name-only", old, new).stdout.splitlines(),
                          rec["zone"])
        for old, new in moves)
