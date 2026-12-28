from __future__ import annotations

import json
from functools import partial
from pathlib import Path

from dan.failures.integration import step_failed
from dan.landing.checks.g7_selected_nothing import g7_selected_nothing
from dan.landing.folders.guards import require_landing
from dan.landing.land_files import (
    INTEGRATION_FOLDER,
    LANDING_FILE,
)
from dan.landing.landing.outcomes import step_lines
from dan.landing.landing.step_fault import step_fault
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import Lock, team_env
from dan.landing.publication.gate import prove_landing
from dan.landing.records.record_integration_result import record_integration_result
from dan.landing.shared.commands import die, now, out
from dan.landing.shared.records import save_record
from dan.landing.shared.tool_fault_notice import tool_fault_notice
from dan.landing.shared.without_dead_g7 import without_dead_g7
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file

PASSED, FAILED = 0, 3


def cmd_g7_run(ports: LandingPorts, team: Team, a: object) -> None:
    require_landing(ports, "combined-tests-run", team)
    rec = _landing(ports, team)
    if jin2(team.m):
        ok = prove_landing(ports, team, team.root / INTEGRATION_FOLDER, rec)
        with Lock(ports, team):
            waiting = _read(ports, team)
            if any(rec.get(key) != waiting.get(key) for key in ("time", "position", "g7_started")):
                die(ports, "combined-tests-run: the waiting landing changed; no proof saved", FAILED)
            waiting.pop("g7_tested", None)
            waiting["result_ids"] = rec["result_ids"]
            if ok:
                waiting["g7_tested"] = rec["g7_tested"]
            save_record(ports, team.dir / LANDING_FILE, waiting)
        ports.emit(f"combined-tests-run: {int(ok)} of 1 steps passed", flush=True)
        raise SystemExit(PASSED if ok else FAILED)
    steps = [(s["step"], s["command"]) for s in rec.get("g7", [])]
    if not steps:
        ports.emit("combined-tests-run: no combined integration test steps wait")
        raise SystemExit(PASSED)
    folder = team.root / INTEGRATION_FOLDER
    tip = out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
    results = step_results(ports, folder, steps, team_env(ports, team, "integration"),
                           on_result=partial(_judge_and_print, ports, team, folder), keep_text=True)
    failures = _record_step_failures(ports, team, rec, folder, results)
    record_integration_result(ports, team, "g7-passed", "fail" if failures else "pass", tip)
    passed = sum(r["outcome"] == "PASS" for r in results)
    ports.emit(f"combined-tests-run: {passed} of {len(results)} steps passed", flush=True)
    raise SystemExit(FAILED if failures else PASSED)


def _record_step_failures(ports: LandingPorts, team: Team, rec: dict, folder: Path, results: list[dict]) -> list[dict]:
    failures = []
    faults = []
    for result in results:
        if not step_failed(result["outcome"]):
            continue
        entry = {"step": result["name"], "check": None, "tests": []}
        if result.get("selected_nothing"):
            entry["selected_nothing"] = True
        elif reason := step_fault(ports, folder, result):
            entry["fault"] = reason
            faults.append((f"combined integration test step {result['name']}: {reason}", result["seconds"] / 60))
        failures.append(entry)
    _record_failed(ports, team, rec, [entry["step"] for entry in failures], failures)
    if position := rec.get("position"):
        for reason, minutes in faults:
            tool_fault_notice(
                ports, team, position, reason, tool="combined integration tests rerun", program="codeteam-land",
                folder=str(folder), minutes_lost=minutes,
            )
    return failures


def _landing(ports: LandingPorts, team: Team) -> dict:
    with Lock(ports, team):
        rec = _read(ports, team)
        live = without_dead_g7(ports, rec)
        if "g7_started" in live:
            die(ports, f"combined-tests-run: combined integration tests started at {live['g7_started']} "
                       f"(combined-tests-run pid {live['g7_pid']}) still run")
        if jin2(team.m):
            for key in (
                "g7",
                "g7_placeless",
                "g7_tested",
                "g7_failed",
                "g7_failures",
                "g7_check_again",
                "result_ids",
            ):
                rec.pop(key, None)
        elif not rec.get("g7"):
            return rec
        rec["g7_started"] = now(ports)
        rec["g7_pid"] = ports.pid
        rec["g7_birth"] = ports.proc.birth(ports.pid)
        save_record(ports, team.dir / LANDING_FILE, rec)
    return rec


def _record_failed(ports: LandingPorts, team: Team, ran: dict, failed: list[str], failures: list[dict]) -> None:
    """Save the names of the failed steps as the waiting record's "g7_failed" ([] when none failed), which
    land-verdict reads (fail_batch on a fail, _check_rerun on a pass), and their failure entries beside it as
    "g7_failures" ([] when none failed); re-read under the landing lock, as the steps ran without it. No landing
    waits any more, or another one (a different "time") waits in its place: nothing is saved."""
    path = team.dir / LANDING_FILE
    with Lock(ports, team):
        if not is_file(path, ports=ports):
            return
        rec = json.loads(ports.files.read_text(path))
        if rec.get("time") != ran.get("time"):
            return
        rec["g7_failed"] = failed
        rec["g7_failures"] = failures
        save_record(ports, path, rec)


def _read(ports: LandingPorts, team: Team) -> dict:
    path = team.dir / LANDING_FILE
    if not is_file(path, ports=ports):
        die(ports, "combined-tests-run: no landing waits for a verdict")
    return json.loads(ports.files.read_text(path))


def _judge_and_print(ports: LandingPorts, team: Team, folder: Path, result: dict) -> None:
    g7_selected_nothing(ports, team, folder, result)
    lines = step_lines(result)
    if step_failed(result["outcome"]):
        lines = [line for line in lines if not line.startswith("  | ")]
        lines += [f"  | {line}" for line in result["text"].splitlines()]
    for line in lines:
        ports.emit(line, flush=True)
