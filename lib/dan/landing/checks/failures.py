from __future__ import annotations

from pathlib import Path

from dan.failures.integration import step_failed
from dan.landing.checks.bare_test_id import bare_test_id
from dan.landing.folders.failed_ids import failed_ids
from dan.landing.landing.file_tests import file_tests
from dan.landing.landing.roots import lane_rec
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import team_env
from dan.landing.queue.followups import step_owner
from dan.landing.queue.timing import is_test_step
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


def _rerun_plan(ports: LandingPorts, team: Team, rec: dict, entries: list[dict]) -> dict[tuple[str, str], list[str]]:
    recorded = {step["step"]: step["command"] for step in rec["g7"]}
    steps: dict[tuple[str, str], list[str]] = {}
    whole = {entry["step"] for entry in entries if not entry["tests"]}
    for entry in entries:
        name = entry["step"]
        if name in whole:
            steps[name, recorded[name]] = []
            continue
        zone = step_owner(team, name, ports=ports) if is_test_step(name) else "orc"
        if lane_rec(team, zone).get("test"):
            steps.setdefault((name, recorded[name]), []).extend(entry["tests"])
            continue
        by_file: dict[str, list[str]] = {}
        for test in entry["tests"]:
            by_file.setdefault(bare_test_id(test).partition("::")[0], []).append(test)
        commands = file_tests(ports, team, zone, "land", by_file)
        for ids, (_, cmd) in zip(by_file.values(), commands, strict=True):
            steps.setdefault((name, cmd), []).extend(ids)
    return steps


def rerun_g7_steps(ports: LandingPorts, team: Team, folder: Path, rec: dict, entries: list[dict]) -> list[dict]:
    steps = _rerun_plan(ports, team, rec, entries)
    results = step_results(ports, folder, list(steps), team_env(ports, team, "integration"), concurrent=False)
    failed = []
    for requested, result in zip(steps.values(), results, strict=True):
        name = result["name"]
        ports.emit(f"G7 rerun in {folder}: {name}: {result['outcome']}")
        if step_failed(result["outcome"]):
            failed.append({"step": name, "check": None,
                           "tests": requested and (failed_ids(ports, folder, [result]) or requested)})
    return failed
