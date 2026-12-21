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
from dan.landing.validation.land_check_fault import land_check_fault
from dan.landing.validation.outcomes import validation_test_rows
from dan.landing.validation.reruns import sort_failures
from dan.landing.validation.tool_fault_notice import tool_fault_notice
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.review.findings import validation_log


def failing_names(tests: list[dict]) -> set[str]:
    return {test["name"] for test in tests if test["result"] in ("fail", "hung")}


def bisect_probe(ports: LandingPorts, team: Team, a: dict, c: str) -> tuple[dict, set[str]]:
    """Return the probe result and failing names, or unproven and no names on a tool fault.

    Jin proves once. Land-check retries an unfinished run in a separate log and sorts
    load failures out of the final run before returning its failing names.
    """
    try:
        if not jin2(team.m):
            return _land_probe(ports, team, a, c)
        answer = prove_commit(ports, team, c, faults=True)
    except ToolFault as exc:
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
                f"rerun ended {res['result']}; logs: {validation_log(a, c)} and "
                f"{validation_log(a, log)}. Nothing is filed for it and the bisect stopped.",
            )
    tests = validation_test_rows(ports, team, a, log, res)
    if res["result"] not in ("fail", "hung"):
        return res, failing_names(tests)
    row = {"result": res["result"], "seconds": res.get("seconds"), "tests": tests}
    sort_failures(ports, team, a, c, row)
    return res | {"result": row["result"]}, failing_names(row["tests"])


def bisect_base(ports: LandingPorts, team: Team, a: dict, P: str, C: str, target: set[str]) -> set[str] | None:
    """The target names that fail at the bisect's base P too. P's newest validation row answers with none when it is a
    run that passed with every test "pass"; a skip row or a "load" test proves nothing about the target, so P is then
    run once (bisect_probe), printed and logged to BISECT_FILE as a base run. A run that fails or hangs answers the
    target names it fails with; one that passes, or could not run (error, toolchain), answers none. None: the run did
    not finish (broken or unproven, after its rerun)."""
    if jin2(team.m):
        result, names = bisect_probe(ports, team, a, P)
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
    """One probe at c for the bisect of P..C (bisect_probe: a run, and its rerun when it did not finish), printed and
    logged to BISECT_FILE with the last run's result, never to the validation results; its test names come from
    validation_test_rows and its failures are sorted for load, as C's are. c is bad when it fails or hangs with every
    target name, good when it passes or, in the search, fails or hangs with none of them and names its failures (a
    bare "suite" failure, or one naming nothing, hides what broke, so it is not evidence the squash is clean). A
    confirm run is good only when it passes.
    Returns whether c is bad, and why it stops the search (None: decided); (None, None) when the probe's last run did
    not finish (broken or unproven), so the bisect stops with no answer."""
    res, names = bisect_probe(ports, team, a, c)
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
