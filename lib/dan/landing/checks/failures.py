from __future__ import annotations

from pathlib import Path

from dan.failures.integration import step_failed
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import team_env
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


def rerun_g7_steps(ports: LandingPorts, team: Team, folder: Path, rec: dict, entries: list[dict]) -> list[dict]:
    recorded = {step["step"]: step["command"] for step in rec["g7"]}
    steps = [(name, recorded[name]) for name in dict.fromkeys(entry["step"] for entry in entries)]
    results = step_results(ports, folder, steps, team_env(ports, team, "integration"), concurrent=False)
    failed = []
    for (name, _), result in zip(steps, results):
        ports.emit(f"G7 rerun in {folder}: {name}: {result['outcome']}")
        if step_failed(result["outcome"]):
            failed.append({"step": name, "check": None, "tests": []})
    return failed
