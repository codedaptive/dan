from __future__ import annotations

from functools import partial
from pathlib import Path

from dan.failures.integration import step_failed
from dan.landing.checks.g7_no_tests import g7_no_tests
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.landing.step_fault import step_fault
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import team_env
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def failing_entries(entries: list[dict], run: list[dict]) -> list[dict]:
    """Return the entries whose steps failed in the run, in entry order."""
    failed = {r["step"] for r in run}
    return [entry for entry in entries if entry["step"] in failed]


def rerun_g7_steps(
    ports: LandingPorts, team: Team, folder: Path, rec: dict, entries: list[dict]
) -> list[dict]:
    recorded = {step["step"]: step["command"] for step in rec["g7"]}
    steps = [(name, recorded[name]) for name in dict.fromkeys(entry["step"] for entry in entries)]
    failed = []
    for result in _run_steps(ports, team, folder, steps):
        name = result["name"]
        ports.emit(f"G7 rerun in {folder}: {name}: {result['outcome']}")
        if not result.get("selected_nothing") and (reason := step_fault(ports, folder, result)):
            raise ToolFault(f"G7 rerun of {name}: {reason}")
        if step_failed(result["outcome"]):
            failed.append({"step": name, "check": None, "tests": []})
    return failed


def _run_steps(ports: LandingPorts, team: Team, folder: Path, steps: list[tuple[str, str]]) -> list[dict]:
    for name, command in steps:
        _check_parses(ports, folder, name, command)
    try:
        return step_results(ports, folder, steps, team_env(ports, team, "integration"), concurrent=False,
                            on_result=partial(g7_no_tests, ports, team, folder), keep_text=True)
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
