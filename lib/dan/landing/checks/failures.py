from __future__ import annotations

from pathlib import Path

from dan.failures.integration import step_failed
from dan.landing.checks.rerun_ran_ids import rerun_ran_ids
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.landing.step_fault import step_fault
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import team_env
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def failing_entries(entries: list[dict], run: list[dict]) -> list[dict]:
    """The entries ({"step", "check", "tests"}, as g7_test_failures gives them) that fail in run, a run's failure
    entries: an entry with tests when each of its tests fails in run under the same step; one with no tests by its
    check when it has one (run holds that check under the same step), else by its step (run holds any failure of that
    step). A step run fails whole (check None, tests []) names no test, so it fails no entry that names tests."""
    failed = (
        {(r["step"], "step") for r in run}
        | {(r["step"], "check", r["check"]) for r in run}
        | {(r["step"], "test", test) for r in run for test in r["tests"]}
    )
    return [entry for entry in entries if failed.issuperset(_keys(entry))]


def _keys(entry: dict) -> set[tuple]:
    if entry["tests"]:
        return {(entry["step"], "test", test) for test in entry["tests"]}
    if entry["check"] is not None:
        return {(entry["step"], "check", entry["check"])}
    return {(entry["step"], "step")}


def rerun_g7_steps(
    ports: LandingPorts, team: Team, folder: Path, rec: dict, entries: list[dict]
) -> tuple[list[dict], set[tuple[str, str]]]:
    recorded = {step["step"]: step["command"] for step in rec["g7"]}
    requested: dict[str, dict[str, None]] = {}
    for entry in entries:
        requested.setdefault(entry["step"], {}).update(dict.fromkeys(entry["tests"]))
    steps = [(name, recorded[name]) for name in requested]
    failed = []
    skipped: set[tuple[str, str]] = set()
    for result in _run_steps(ports, team, folder, steps):
        name = result["name"]
        ports.emit(f"G7 rerun in {folder}: {name}: {result['outcome']}")
        statuses = _requested_results(ports, folder, result, list(requested[name]))
        skipped.update((name, test) for test, status in statuses.items() if status == "skipped")
        if step_failed(result["outcome"]):
            tests = [test for test, status in statuses.items() if status == "failed"]
            failed.append({"step": name, "check": None, "tests": tests})
    return failed, skipped


def _run_steps(ports: LandingPorts, team: Team, folder: Path, steps: list[tuple[str, str]]) -> list[dict]:
    for name, command in steps:
        _check_parses(ports, folder, name, command)
    try:
        return step_results(ports, folder, steps, team_env(ports, team, "integration"), concurrent=False, keep_text=True)
    except ProcessError as error:
        names = ", ".join(name for name, _ in steps)
        raise ToolFault(f"G7 rerun of {names}: could not start: {error}") from error


def _check_parses(ports: LandingPorts, folder: Path, name: str, command: str) -> None:
    try:
        result = ports.proc.run(["/bin/sh", "-n", "-c", command], cwd=str(folder))
    except ProcessError as error:
        raise ToolFault(f"G7 rerun of {name}: could not start /bin/sh -n: {error}") from error
    if result.returncode:
        first = next(iter(result.error_text().splitlines()), "")
        raise ToolFault(f"G7 rerun of {name}: does not parse (/bin/sh -n exit {result.returncode}): {first}")


def _requested_results(ports: LandingPorts, folder: Path, result: dict, requested: list[str]) -> dict[str, str]:
    name = result["name"]
    if reason := step_fault(ports, folder, result):
        raise ToolFault(f"G7 rerun of {name}: {reason}")
    if not requested:
        return {}
    ran = rerun_ran_ids(ports, folder, result)
    if missing := [test for test in requested if test not in ran]:
        raise ToolFault(f"G7 rerun of {name}: requested tests did not run: {', '.join(missing)}")
    return {test: ran[test] for test in requested}
