from __future__ import annotations

import json
import shlex
from pathlib import Path

import dan.landing.checks.covers as checks_covers
import dan.landing.checks.inventory as checks_inventory
import dan.landing.checks.selection as checks_selection
from dan.landing.landing.workspace import team_env
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def ccjin_units_proven(ports: LandingPorts, team: Team, tree: Path, zone: str) -> bool:
    """Whether ccjin's verdict stands proven for every one of the zone's unit check ids (zone_check_ids; SPEC v5.5 §1
    principle 8): `ccjin status <ids> --json` run in tree with the team's unit env lists each id with verdict
    "proven". True when the zone has no unit id. False when a check file cannot be read, ccjin is not found, its
    answer cannot be read, or an id is missing or not proven. No commit is read."""
    try:
        ids = checks_selection.zone_check_ids(ports, team, tree, zone, "unit")
    except ValueError:
        return False
    if not ids:
        return True
    ccjin = ports.find_tool("ccjin")[0]
    if ccjin is None:
        return False
    checks = checks_inventory.ccjin_answer(
        ports, ccjin, ["status", *ids, "--json"], tree, team_env(ports, team, "unit")
    )
    if checks is None:
        return False
    verdicts = {check.get("id"): check.get("verdict") for check in checks}
    return all(verdicts.get(check) == "proven" for check in ids)


def ccjin_g7_steps(
    ports: LandingPorts, team: Team, folder: Path, zones: list[str], paths: list[str]
) -> tuple[list[tuple[str, str]], list[str]]:
    """G7's integration test step on a ccjin team (SPEC-tatertot-stage5 §1 "Which integration checks run", §2 G7), in
    place of zone_steps: every integration check whose covers take in a file the batch changed, whatever form the
    reached zones' lanes take. With ccjin 0.4.0 or later the selectors are _selectors' paths and check ids; before
    0.4.0, or with no ccjin found, ["."], every root-declared integration check. With no selectors, or when
    ccjin_has_checks says no check matches them, nothing runs: a line is printed and every reached zone is returned
    as having no check. Otherwise one step, ("ccjin integration", with " (<zones>)" when zones is not empty;
    `<ccjin> run --level integration <selectors...>`, each word shell-quoted; "ccjin" when it is not found, so the
    step fails when run), and no zone is returned. A status answer that cannot be read prints one line and keeps the
    step, which then fails at G7 on its own."""
    ccjin = ports.find_tool("ccjin")[0]
    env = team_env(ports, team, "integration")
    selectors = (
        _selectors(ports, ccjin, folder, env, paths)
        if ccjin and ports.receipts.version(folder, env=env) >= (0, 4, 0)
        else ["."]
    )
    checks = bool(selectors) and (
        not ccjin or checks_inventory.ccjin_has_checks(ports, ccjin, "integration", selectors, folder, env)
    )
    if checks is False:
        ports.emit("G7: no integration check covers this batch, nothing runs")
        return [], list(zones)
    if isinstance(checks, str):
        ports.emit(f"G7: {checks}; its ccjin step runs and fails on it")
    words = (ccjin or "ccjin", "run", "--level", "integration", *selectors)
    name = f"ccjin integration ({', '.join(zones)})" if zones else "ccjin integration"
    return [(name, " ".join(shlex.quote(word) for word in words))], []


def _selectors(ports: LandingPorts, ccjin: str, folder: Path, env: dict, paths: list[str]) -> list[str]:
    """The batch's paths that are files in folder, in paths order, then from `ccjin checks --json` the ids of the
    integration checks whose covers take in a path that is not a file in folder (in_cover: the batch deleted it;
    ccjin selects only paths in the git index, and at G7 the deletion is committed, so it would select no check for
    it), and of those with covers [] (the whole repository, so every batch), in the answer's order, without
    duplicates.
    ["."] (every integration check: none can be ruled out) with one printed line when the checks answer is not
    JSON, has an "error" key or has no checks list."""
    answer = ports.receipts.capture(folder, ["checks", "--json"], env=env)
    try:
        listed = json.loads(answer.stdout)
    except ValueError:
        listed = None
    if not (isinstance(listed, dict) and "error" not in listed and isinstance(listed.get("checks"), list)):
        ports.emit(
            f"G7: ccjin checks --json answered (exit {answer.returncode}): "
            f"{(answer.text().strip() or answer.error_text().strip())[:300]}; every integration check runs"
        )
        return ["."]
    deleted = [path for path in paths if not is_file(folder / path, ports=ports)]
    ids = [
        check["id"]
        for check in listed["checks"]
        if check["level"] == "integration" and checks_covers.in_cover(check["covers"], deleted)
    ]
    return list(dict.fromkeys([*(path for path in paths if is_file(folder / path, ports=ports)), *ids]))
