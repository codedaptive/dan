from __future__ import annotations

import json
from functools import partial
from pathlib import Path
from typing import cast

import dan.landing.checks.owners as checks_owners
from dan.failures.integration import step_failed
from dan.landing.checks.copy_unplaced import copy_unplaced
from dan.landing.checks.g7_empty_selection import g7_empty_selection
from dan.landing.checks.g7_kept_records import g7_kept_records
from dan.landing.checks.g7_record import g7_record
from dan.landing.checks.g7_step import g7_step
from dan.landing.checks.held_notices import HeldNotices
from dan.landing.folders.guards import require_v55
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.landing.landing.outcomes import step_lines
from dan.landing.landing.refusal_fault import refusal_fault
from dan.landing.landing.refusal_notice import refusal_notice
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import Lock, team_env
from dan.landing.publication.gate import prove_landing
from dan.landing.shared.commands import die, now
from dan.landing.shared.records import save_record
from dan.landing.shared.without_dead_g7 import without_dead_g7
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file

PASSED, FAILED = 0, 3


def cmd_g7_run(ports: LandingPorts, team: Team, a: object) -> None:
    require_v55(ports, "g7-run", team)
    step = getattr(a, "step", None)
    second = getattr(a, "second", False)
    if not jin2(team.m) and not second:
        _plan_missing(ports, team)
    elif step is not None:
        die(ports, "g7-run --step: a ccjin (jin 2) team's G7 is one proof with no steps; run g7-run")
    rec, steps = _landing(ports, team, step, second)
    if jin2(team.m):
        ok = prove_landing(ports, team, team.root / INTEGRATION_FOLDER, rec)
        with Lock(ports, team):
            waiting = _read(ports, team)
            if any(rec.get(key) != waiting.get(key) for key in ("time", "position", "g7_started")):
                die(ports, "g7-run: the waiting landing changed; no proof saved", FAILED)
            waiting["result_ids"] = rec["result_ids"]
            for key in ("g7_tested", "g7_jin_failed"):
                waiting.pop(key, None)
                if key in rec:
                    waiting[key] = rec[key]
            save_record(ports, team.dir / LANDING_FILE, waiting)
        ports.emit(f"g7-run: {int(ok)} of 1 steps passed", flush=True)
        raise SystemExit(PASSED if ok else FAILED)
    if not steps:
        ports.emit("g7-run: no G7 steps wait")
        raise SystemExit(PASSED)
    folder = team.root / INTEGRATION_FOLDER
    results = step_results(ports, folder, steps, team_env(ports, team, "integration"),
                           team=team, on_result=partial(_judge_and_print, ports, team, folder), keep_text=True)
    failed = any(step_failed(r["outcome"]) for r in results)
    passed = sum(r["outcome"] == "PASS" for r in results)
    _record_failed(ports, team, rec, results, merge=step is not None, second=second)
    ports.emit(f"g7-run: {passed} of {len(results)} steps passed", flush=True)
    raise SystemExit(FAILED if failed or (second and passed != len(results)) else PASSED)


def _plan_missing(ports: LandingPorts, team: Team) -> None:
    with Lock(ports, team):
        waiting = _read(ports, team)
        if "g7" in waiting:
            return
    rec = dict(waiting)
    planning = HeldNotices(team)
    checks_owners.g7_steps(ports, cast(Team, planning), team.root / INTEGRATION_FOLDER, rec)
    with Lock(ports, team):
        current = _read(ports, team)
        if any(current.get(key) != waiting.get(key) for key in ("time", "position")):
            die(ports, "g7-run: the waiting landing changed; no proof saved", FAILED)
        current["g7"] = rec["g7"]
        copy_unplaced(rec, current)
        save_record(ports, team.dir / LANDING_FILE, current)
        for notice in planning.notices:
            team.notify(*notice)


def _landing(ports: LandingPorts, team: Team, step: str | None, second: bool) -> tuple[dict, list[tuple[str, str]]]:
    with Lock(ports, team):
        rec = _read(ports, team)
        steps = [g7_step(ports, rec, step)] if step is not None else []
        live = without_dead_g7(ports, rec)
        if "g7_started" in live:
            die(ports, f"g7-run: G7 started at {live['g7_started']} (g7-run pid {live['g7_pid']}) still runs")
        if second and not rec.get("g7_second"):
            die(ports, "g7-run --second: no second G7 steps wait")
        if jin2(team.m):
            for key in ("g7", "g7_placeless", "g7_tested", "g7_jin_failed", "g7_failed", "g7_failures",
                        "g7_result", "g7_check_again", "result_ids"):
                rec.pop(key, None)
        elif step is None:
            plan = rec["g7_second"] if second else rec.get("g7", [])
            steps = [(s["step"], s["command"]) for s in plan]
            if not steps:
                return rec, steps
            if second:
                rec["g7_second_passed"] = False
        rec["g7_started"] = now(ports)
        rec["g7_pid"] = ports.pid
        rec["g7_birth"] = ports.proc.birth(ports.pid)
        save_record(ports, team.dir / LANDING_FILE, rec)
    return rec, steps


def _record_failed(ports: LandingPorts, team: Team, ran: dict, results: list[dict], *, merge: bool, second: bool) -> None:
    path = team.dir / LANDING_FILE
    with Lock(ports, team):
        for result in results:
            if result["outcome"] == "REFUSED":
                refusal_notice(ports, team, ran["position"], result["refused"])
            elif "pre_test_stop" in result:
                refusal_fault(ports, team, team.root / INTEGRATION_FOLDER, result["pre_test_stop"], result["seconds"])
                refusal_notice(ports, team, ran["position"], result["pre_test_stop"])
        if any("records" in result for result in results):
            results = g7_kept_records(ports, team, ran["position"], results)
        if not is_file(path, ports=ports):
            return
        rec = json.loads(ports.files.read_text(path))
        if rec.get("time") != ran.get("time"):
            return
        if second:
            if rec.get("reach_answer") != ran["reach_answer"] or rec.get("position") != ran.get("position"):
                die(ports, "g7-run --second: the waiting landing changed; no proof saved", FAILED)
            first = rec.get("g7", [])
            completed = {s["step"] for s in rec.get("g7_result", {}).get("steps", [])}
            completed.difference_update(s["step"] for s in rec["g7_second"])
            rec["g7"] = [s for s in first if s["step"] in completed] + rec["g7_second"]
            g7_record(rec, results, True)
            rec["g7"] = first
            rec["g7_second_passed"] = all(r["outcome"] == "PASS" for r in results)
        else:
            g7_record(rec, results, merge)
        save_record(ports, path, rec)


def _read(ports: LandingPorts, team: Team) -> dict:
    path = team.dir / LANDING_FILE
    if not is_file(path, ports=ports):
        die(ports, "g7-run: no landing waits for a verdict")
    return json.loads(ports.files.read_text(path))


def _judge_and_print(ports: LandingPorts, team: Team, folder: Path, result: dict) -> None:
    """Judge one finished step by its zone's tests in folder (g7_empty_selection), then print its lines at once, so a long
    run shows each step as it ends: a failed step with its whole output (result["text"], kept by keep_text), not
    step_lines' last 30 lines."""
    g7_empty_selection(ports, team, folder, result)
    lines = step_lines(result)
    if step_failed(result["outcome"]):
        lines = lines[:1] + [f"  | {line}" for line in result["text"].splitlines()]
    for line in lines:
        ports.emit(line, flush=True)
