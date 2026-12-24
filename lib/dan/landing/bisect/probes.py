from __future__ import annotations

from functools import partial

from dan.landing.checks.proof import failures, prove_commit, result_ids
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.land_files import (
    BISECT_FILE,
    UNFINISHED,
)
from dan.landing.records.lines import append_row
from dan.landing.shared.commands import now
from dan.landing.validation.check import check_at
from dan.landing.validation.disk import disk_check
from dan.landing.validation.history import validation_rows
from dan.landing.validation.kept_log import kept_log
from dan.landing.validation.land_check_fault import land_check_fault
from dan.landing.validation.outcomes import validation_test_rows
from dan.landing.validation.reruns import sort_failures
from dan.landing.validation.tool_fault_notice import tool_fault_notice
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def failing_names(tests: list[dict]) -> set[str]:
    return {test["name"] for test in tests if test["result"] in ("fail", "hung")}


def bisect_probe(
    ports: LandingPorts, team: Team, a: dict, c: str, *, faults: bool = False
) -> tuple[dict, set[str]]:
    """Return the probe result and failing names. On a tool fault, notify creator and return
    unproven with no names, or raise ToolFault without notice when faults=True.

    Jin proves once. Land-check retries an unfinished run in a separate log and sorts
    load failures out of the final run before returning its failing names.
    """
    try:
        if not jin2(team.m):
            return _land_probe(ports, team, a, c)
        answer = prove_commit(ports, team, c, faults=True)
    except ToolFault as exc:
        if faults:
            raise
        tool_fault_notice(ports, team, c, str(exc))
        return {"result": "unproven", "detail": str(exc)}, set()
    names = failures(answer)
    result = "pass" if answer["exit"] == 0 else "fail" if names and not answer["remaining"] else "unproven"
    return {"result": result, "result_ids": result_ids(answer)}, names


def _land_probe(ports: LandingPorts, team: Team, a: dict, c: str) -> tuple[dict, set[str]]:
    disk = partial(disk_check, ports) if not a.get("local") else None
    res = check_at(ports, team, a, c, "validation", disk)
    if reason := land_check_fault(res):
        raise ToolFault(reason)
    log = c
    if res["result"] in UNFINISHED:
        first, log = res["result"], f"{c}-rerun"
        res = check_at(ports, team, a, c, "validation", disk, log=log)
        if reason := land_check_fault(res):
            raise ToolFault(reason)
        if res["result"] in UNFINISHED:
            team.notify(
                "creator",
                "NOTE",
                f"codeteam {team.manifest.stem}: a bisect's validation run at {c[:10]} ended {first}, and its "
                f"rerun ended {res['result']}; logs: {kept_log(ports, team, a, c)} and "
                f"{kept_log(ports, team, a, log)}. Nothing is filed for it and the bisect stopped.",
            )
    tests = validation_test_rows(ports, team, a, log, res)
    if res["result"] not in ("fail", "hung"):
        return res, failing_names(tests)
    row = {"result": res["result"], "seconds": res.get("seconds"), "tests": tests}
    sort_failures(ports, team, a, c, row)
    return res | {"result": row["result"]}, failing_names(row["tests"])


def bisect_base(ports: LandingPorts, team: Team, a: dict, P: str, C: str, target: set[str]) -> set[str] | None:
    """Return target names that also fail at P, or None for an unfinished probe.

    Jin always probes P and raises ToolFault without notice if it cannot run.
    Land-check reuses P's newest validation only if every test passed without a skip.
    Otherwise it prints and logs the base probe to BISECT_FILE.
    """
    if jin2(team.m):
        result, names = bisect_probe(ports, team, a, P, faults=True)
        return None if result["result"] == "unproven" else target & names
    row = next((row for row in reversed(validation_rows(ports, team)) if row["commit"] == P), None)
    if (
        row
        and row["result"] == "pass"
        and not row.get("skipped")
        and all(test["result"] == "pass" for test in row["tests"])
    ):
        return set()
    res, names = bisect_probe(ports, team, a, P)
    ports.output(f"bisect {P[:10]}..{C[:10]}: base {P[:10]} {res['result']}")
    append_row(
        ports.files,
        team.dir / BISECT_FILE,
        {
            "time": now(ports),
            "failed": C,
            "from": P,
            "commit": P,
            "result": res["result"],
            "failing": sorted(names),
            "base": True,
        },
    )
    if res["result"] in UNFINISHED:
        return None
    return target & names if res["result"] in ("fail", "hung") else set()


def bisect_step(
    ports: LandingPorts, team: Team, a: dict, P: str, C: str, c: str, target: set[str], confirm: bool = False
) -> tuple[bool | None, str | None]:
    """Probe c in P..C and return whether it is bad and any reason to stop the search.

    A Jin tool fault raises ToolFault without notice. Only land-check logs to BISECT_FILE.
    An unfinished probe returns (None, None). A failure or hang matching every target is bad.
    A pass is good. Outside confirmation, named failures missing all targets are also good,
    unless land-check reports a generic "suite" failure.
    """
    res, names = bisect_probe(ports, team, a, c, faults=jin2(team.m))
    ports.output(f"bisect {P[:10]}..{C[:10]}: {c[:10]} {res['result']}")
    if not jin2(team.m):
        append_row(
            ports.files,
            team.dir / BISECT_FILE,
            {"time": now(ports), "failed": C, "from": P, "commit": c, "result": res["result"], "failing": sorted(names)},
        )
    if res["result"] in UNFINISHED:
        return None, None
    failed = res["result"] in ("fail", "hung")
    if failed and target <= names:
        return True, None
    if res["result"] == "pass" or (failed and not confirm and names and not target & names and (jin2(team.m) or "suite" not in names)):
        return False, None
    if failed:
        return False, f"{c[:10]} fails differently: {', '.join(sorted(names)) or 'nothing named'}"
    return False, f"{c[:10]} could not be validated: {res['result']}"
