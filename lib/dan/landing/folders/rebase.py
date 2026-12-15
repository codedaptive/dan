from __future__ import annotations

import json
from pathlib import Path

from dan.landing.checks.record import git_stdout
from dan.manifest.reader import runs_ccjin
from dan.landing.landing.workspace import team_env
from dan.landing.reach.paths import touches_zone
from dan.landing.shared.commands import git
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
    """After a clean move, keep checks proven now or proven before and untouched by the overlap."""
    if not (runs_ccjin(team) and result.status == "moved" and not result.conflicts):
        return False
    after = ccjin_unit_status(ports, team, rec["tree"])
    if not after:
        return False
    untouched = _untouched(ports, rec["tree"], touched) if touched is not None else set()
    stands = True
    for check, verdict in after.items():
        if verdict == "proven" or (before is not None and before.get(check) == "proven" and check in untouched):
            print(f"receipt stands: {check}")
        else:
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
            and (not touched or not ports.in_cover(check["covers"], touched))}


def rebase_touch(ports: LandingPorts, tree: str, zone_tip: str) -> list[str] | None:
    """Paths changed or reached by both sides before a move, or None if either side is unknown."""
    try:
        old = git_stdout(ports, tree, "merge-base", "HEAD", zone_tip)
        if old == zone_tip:
            return []
        zone = git_stdout(ports, tree, "diff", "--name-only", old, zone_tip).splitlines()
        request = [path for path in git_stdout(ports, tree, "diff", "--name-only", old, "HEAD").splitlines()
                   if not path.startswith("validation/jin/")]
    except RuntimeError:
        return None
    ting = ports.find_tool("ccting")[0]
    if not ting:
        return None
    left = _reach(ports, ting, tree, zone)
    right = _reach(ports, ting, tree, request)
    if left is None or right is None:
        return None
    return sorted(left & right)


def _reach(ports: LandingPorts, ting: str, tree: str, files: list[str]) -> set[str] | None:
    if not files:
        return set()
    try:
        run = ports.proc.run([ting, "affected", "-j", "-p", tree, *files],
                             cwd=tree, stdin=None)
        answer = json.loads(record_text(run.stdout, "strict"))
    except (ProcessError, ValueError):
        return None
    if run.returncode or not isinstance(answer, dict) or not isinstance(answer.get("affectedTests"), list):
        return None
    reasons = (answer.get("completeness") or {}).get("reasons") or []
    if any(isinstance(reason, dict) and reason.get("kind") in ("incomplete-index", "unresolved") for reason in reasons):
        return None
    paths = set(files)
    for entry in answer["affectedTests"]:
        if isinstance(entry, dict):
            entry = entry.get("file") or entry.get("path")
        if not isinstance(entry, str):
            return None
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
