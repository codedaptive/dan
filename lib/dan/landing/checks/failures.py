from __future__ import annotations

import shlex
from pathlib import Path

from dan.failures.integration import step_failed
from dan.landing.checks.bare_test_id import bare_test_id
from dan.landing.checks.rerun_ran_ids import rerun_ran_ids
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.folders.failed_ids import failed_ids
from dan.landing.landing.file_test_steps import file_test_steps
from dan.landing.landing.roots import lane_rec
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import team_env
from dan.landing.queue.followups import step_owner
from dan.landing.queue.timing import is_test_step
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def failing_entries(entries: list[dict], run: list[dict], *, exact: bool = False) -> list[dict]:
    """Exact (the base comparison): named tests by every ID the run names, other failures by the same outcome of
    their step. Otherwise (a trial): any failure of the step, and a run naming no test fails every test it ran."""
    failed = (
        {(r["step"], "outcome", r.get("outcome", "FAIL")) for r in run}
        | {(r["step"], "check", r["check"]) for r in run}
        | {(r["step"], "test", test) for r in run
           for test in (r["tests"] or ([] if exact else r.get("requested", [])))}
    )
    if not exact:
        failed |= {(r["step"], "step") for r in run}
    return [entry for entry in entries if failed.issuperset(_keys(entry, exact))]


def _keys(entry: dict, exact: bool) -> set[tuple]:
    if entry["tests"]:
        return {(entry["step"], "test", test) for test in entry["tests"]}
    if entry["check"] is not None:
        return {(entry["step"], "check", entry["check"])}
    if exact:
        return {(entry["step"], "outcome", entry.get("outcome", "FAIL"))}
    return {(entry["step"], "step")}


def _rerun_plan(ports: LandingPorts, team: Team, rec: dict, entries: list[dict]) -> dict[tuple[str, str], list[str]]:
    recorded = {step["step"]: step["command"] for step in rec["g7"]}
    steps: dict[tuple[str, str], list[str]] = {}
    crates: dict[str, list[str]] = {}
    whole = {entry["step"] for entry in entries if not entry["tests"]}
    for entry in entries:
        name = entry["step"]
        if name in whole:
            steps[name, recorded[name]] = []
            continue
        if entry.get("crate"):
            crates.setdefault(name, []).extend(entry["tests"])
            continue
        for cmd, ids in _test_commands(ports, team, name, recorded[name], entry["tests"]):
            steps.setdefault((name, cmd), []).extend(ids)
    for name, ids in crates.items():
        args = shlex.quote("-- --exact " + " ".join(ids))
        steps[name, f"( export CARGO_TEST_ARGS={args}; {recorded[name]}\n)"] = ids
    return steps


def _test_commands(ports: LandingPorts, team: Team, name: str, command: str, tests: list[str]):
    zone = step_owner(team, name, ports=ports) if is_test_step(name) else "orc"
    if lane_rec(team, zone).get("test"):
        yield command, tests
        return
    by_file: dict[str, list[str]] = {}
    for test in tests:
        by_file.setdefault(bare_test_id(test).partition("::")[0], []).append(test)
    commands = file_test_steps(ports, team, zone, "land", by_file)
    for ids, (_, cmd) in zip(by_file.values(), commands, strict=True):
        yield cmd, ids


def rerun_g7_steps(
    ports: LandingPorts, team: Team, folder: Path, rec: dict, entries: list[dict], answered: set[str] | None = None
) -> list[dict]:
    """The failed rows of a rerun of entries' steps; given answered, it gains the name of each step zone-tool answered
    from a record."""
    steps = _rerun_plan(ports, team, rec, entries)
    for name, command in steps:
        _check_parses(ports, folder, name, command)
    try:
        results = step_results(ports, folder, list(steps), team_env(ports, team, "integration"),
                               team=team, concurrent=False)
    except ProcessError as error:
        names = ", ".join(dict.fromkeys(name for name, _ in steps))
        raise ToolFault(f"G7 rerun of {names}: could not start: {error}") from error
    failed = []
    for requested, result in zip(steps.values(), results, strict=True):
        name = result["name"]
        ports.emit(f"G7 rerun in {folder}: {name}: {result['outcome']}")
        if answered is not None and "answered" in result:
            answered.add(name)
        if requested:
            logged = {"records": [*(result.get("records") or []), *result.get("answered", [])]}
            ran = rerun_ran_ids(ports, folder, logged)
            if missing := [test for test in dict.fromkeys(requested) if bare_test_id(test) not in ran]:
                raise ToolFault(f"G7 rerun of {name}: requested tests did not run: {', '.join(missing)}")
        if step_failed(result["outcome"]):
            failed.append({"step": name, "check": None, "outcome": result["outcome"], "requested": requested,
                           "tests": failed_ids(ports, folder, [result]) if requested else []})
    return failed


def _check_parses(ports: LandingPorts, folder: Path, name: str, command: str) -> None:
    try:
        result = ports.proc.run(["/bin/sh", "-n", "-c", command], cwd=str(folder))
    except ProcessError as error:
        raise ToolFault(f"G7 rerun of {name}: could not start /bin/sh -n: {error}") from error
    if result.returncode:
        first = next(iter(result.error_text().splitlines()), "")
        raise ToolFault(f"G7 rerun of {name}: does not parse (/bin/sh -n exit {result.returncode}): {first}")
