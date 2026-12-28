from __future__ import annotations

from functools import partial

from dan.landing.checks.proof import failures, prove_commit, result_ids
from dan.landing.land_files import (
    BISECT_FILE,
    UNFINISHED,
)
from dan.landing.records.lines import append_row
from dan.landing.shared.commands import now
from dan.landing.validation.check import check_at
from dan.landing.validation.disk import disk_check
from dan.landing.validation.history import validation_rows
from dan.landing.validation.outcomes import validation_test_rows
from dan.landing.validation.reruns import sort_failures
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.review.findings import validation_log


def failing_names(tests: list[dict]) -> set[str]:
    return {test["name"] for test in tests if test["result"] in ("fail", "hung")}


def bisect_probe(ports: LandingPorts, team: Team, a: dict, c: str) -> tuple[dict, set[str]]:
    """One validation run at c for a bisect, and one more on c when it ends "broken" or "unproven" (SPEC v5.5: a run
    that did not finish is run once more on the same commit). The rerun writes its own log, <c>-rerun, since
    land-check truncates <c>.log at the start of each run. The tests are read from the last run's log:
    validation_test_rows uses its commit argument only to find the log, so it is handed that run's log name. When the
    rerun ends "broken" or "unproven" too, creator gets one NOTE naming c, the result and both logs. A last run that
    fails or hangs has its failures sorted at c first, as C's are (sort_failures; SPEC v5.5 Stage 7 step 5): a load
    failure is not a failing name, and a run whose every failure is one answers "pass". Returns the last run's result
    and its failing test names."""
    if jin2(team.m):
        answer = prove_commit(ports, team, c)
        names = failures(answer)
        result = "pass" if answer["exit"] == 0 else "fail" if names and not answer["remaining"] else "unproven"
        return {"result": result, "result_ids": result_ids(answer)}, names
    disk = partial(disk_check, ports) if not a.get("local") else None
    res = check_at(ports, team, a, c, "validation", disk)
    log = c
    if res["result"] in UNFINISHED:
        first, log = res["result"], f"{c}-rerun"
        res = check_at(ports, team, a, c, "validation", disk, log=log)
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
    run once (bisect_probe), printed and logged to BISECT_FILE as a base run. Under Jin 2 P is always run. A run that
    fails or hangs answers the target names it fails with; one that passes answers none. None, so it is no answer: a
    fail or hang naming none of the target, or only a bare "suite", or a run that gave no pass, fail or hang (broken or
    unproven after its rerun, error, toolchain, queue fault)."""
    if jin2(team.m):
        result, names = bisect_probe(ports, team, a, P)
        return _base_answer(result["result"], names, target)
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
    return _base_answer(res["result"], names, target)


def _base_answer(result: str, names: set[str], target: set[str]) -> set[str] | None:
    if result == "pass":
        return set()
    hit = target & names
    return hit if result in ("fail", "hung") and hit and not names <= {"suite"} else None


def bisect_step(
    ports: LandingPorts, team: Team, a: dict, P: str, C: str, c: str, target: set[str], mode: str
) -> tuple[bool | None, str | None]:
    """One probe at c for the bisect of P..C (bisect_probe), printed and, outside Jin 2, logged to BISECT_FILE, never
    to the validation results. c is bad only when it fails the same way as C: its result is mode (C's "fail" or "hung")
    and it fails every target name; a bare "suite" on both sides names no test, so it does not count. c is good only
    when it passes. Any other result is unusable.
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
    if res["result"] == "pass":
        return False, None
    if res["result"] not in ("fail", "hung"):
        return False, f"{c[:10]} could not be validated: {res['result']}"
    if res["result"] == mode and target <= names and not target == names == {"suite"}:
        return True, None
    return False, f"{c[:10]} fails differently: {res['result']}, {', '.join(sorted(names)) or 'nothing named'}"
