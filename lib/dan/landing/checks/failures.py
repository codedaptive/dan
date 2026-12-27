from __future__ import annotations

from functools import partial
from pathlib import Path

from dan.failures.integration import step_failed
from dan.landing.checks.g7_paths import g7_paths
from dan.landing.checks.g7_selected_nothing import g7_selected_nothing
from dan.landing.checks.selected_nothing import selected_nothing
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.checks.zone_selection import zone_selection
from dan.landing.landing.step_fault import step_fault
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import team_env
from dan.landing.queue.followups import step_owner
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
    commands = {step["step"]: step["command"] for step in rec["g7"]}
    recorded = [(name, commands[name])
                for name in dict.fromkeys(entry["step"] for entry in entries if not entry.get("selected_nothing"))]
    selected = [(step_owner(team, entry["step"], ports=ports), entry)
                for entry in entries if entry.get("selected_nothing")]
    replanned = _replanned(ports, team, folder, rec, [zone for zone, _ in selected])
    steps = recorded + [step for zone_steps in replanned.values() for step in zone_steps]
    results = iter(_faultless_results(ports, team, folder, steps))
    failed = [{"step": name, "check": None, "tests": []}
              for name, _ in recorded if step_failed(next(results)["outcome"])]
    failed_zones = {zone for zone, zone_steps in replanned.items()
                    if _selection_fails([next(results) for _ in zone_steps])}
    return failed + [entry for zone, entry in selected if zone in failed_zones]


def _replanned(
    ports: LandingPorts, team: Team, folder: Path, rec: dict, zones: list[str]
) -> dict[str, list[tuple[str, str]]]:
    if not zones:
        return {}
    paths = g7_paths(rec)
    return {zone: zone_selection(ports, team, folder, zone, paths) for zone in dict.fromkeys(zones)}


def _selection_fails(results: list[dict]) -> bool:
    return not results or any(r["outcome"] != "PASS" or selected_nothing(r["text"]) for r in results)


def _faultless_results(ports: LandingPorts, team: Team, folder: Path, steps: list[tuple[str, str]]) -> list[dict]:
    results = _run_steps(ports, team, folder, steps)
    for result in results:
        name = result["name"]
        ports.emit(f"combined integration tests rerun in {folder}: {name}: {result['outcome']}")
        if not result.get("selected_nothing") and (reason := step_fault(ports, folder, result)):
            raise ToolFault(f"combined integration tests rerun of {name}: {reason}")
    return results


def _run_steps(ports: LandingPorts, team: Team, folder: Path, steps: list[tuple[str, str]]) -> list[dict]:
    for name, command in steps:
        _check_parses(ports, folder, name, command)
    try:
        return step_results(ports, folder, steps, team_env(ports, team, "integration"), concurrent=False,
                            on_result=partial(g7_selected_nothing, ports, team, folder), keep_text=True)
    except ProcessError as error:
        names = ", ".join(name for name, _ in steps)
        raise ToolFault(f"combined integration tests rerun of {names}: could not start: {error}") from error


def _check_parses(ports: LandingPorts, folder: Path, name: str, command: str) -> None:
    try:
        result = ports.proc.run(["/bin/sh", "-n", "-c", command], cwd=str(folder))
    except ProcessError as error:
        raise ToolFault(f"combined integration tests rerun of {name}: could not start /bin/sh -n: {error}") from error
    if result.returncode:
        first = next(iter(result.error_text().splitlines()), "")
        raise ToolFault(f"combined integration tests rerun of {name}: does not parse (/bin/sh -n exit {result.returncode}): {first}")
