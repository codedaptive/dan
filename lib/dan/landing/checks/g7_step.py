from functools import partial

from dan.failures.integration import step_failed
from dan.landing.checks.g7 import FAILED, PASSED, _print_result, _read
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import Lock, team_env
from dan.landing.shared.commands import die, now
from dan.landing.shared.records import save_record
from dan.landing.shared.without_dead_g7 import without_dead_g7
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def g7_step(ports: LandingPorts, team: Team, name: str) -> None:
    if jin2(team.m):
        die(ports, "g7-run --step: a ccjin (jin 2) team's G7 is one proof with no steps; run g7-run")
    with Lock(ports, team):
        rec = _read(ports, team)
        commands = {s["step"]: s["command"] for s in rec.get("g7", [])}
        if name not in commands:
            die(ports, f"g7-run --step {name}: no such step; the landing's steps: {', '.join(commands)}")
        live = without_dead_g7(ports, rec)
        if "g7_started" in live:
            die(ports, f"g7-run: G7 started at {live['g7_started']} (g7-run pid {live['g7_pid']}) still runs")
        rec["g7_started"] = now(ports)
        rec["g7_pid"] = ports.pid
        rec["g7_birth"] = ports.proc.birth(ports.pid)
        save_record(ports, team.dir / LANDING_FILE, rec)
    result, = step_results(ports, team.root / INTEGRATION_FOLDER, [(name, commands[name])],
                           team_env(ports, team, "integration"), on_result=partial(_print_result, ports),
                           keep_text=True)
    _record_step(ports, team, rec, result)
    ports.emit(f"g7-run: {int(result['outcome'] == 'PASS')} of 1 steps passed", flush=True)
    raise SystemExit(FAILED if step_failed(result["outcome"]) else PASSED)


def _record_step(ports: LandingPorts, team: Team, ran: dict, result: dict) -> None:
    path = team.dir / LANDING_FILE
    with Lock(ports, team):
        if not is_file(path, ports=ports):
            return
        rec = _read(ports, team)
        if rec.get("time") != ran.get("time"):
            return
        entries = {s["step"]: s for s in rec.get("g7_result", {}).get("steps", [])}
        entry = {"step": result["name"], "outcome": result["outcome"]}
        if "records" in result:
            entry["records"] = result["records"]
        entries[result["name"]] = entry
        steps = [entries[s["step"]] for s in rec["g7"] if s["step"] in entries]
        failed = [s["step"] for s in steps if step_failed(s["outcome"])]
        rec["g7_result"] = {"steps": steps, "passed": sum(s["outcome"] == "PASS" for s in steps),
                            "failed": len(failed)}
        if len(steps) == len(rec["g7"]):
            rec["g7_failed"] = failed
            rec["g7_failures"] = [{"step": name, "check": None, "tests": []} for name in failed]
        else:
            rec.pop("g7_failed", None)
            rec.pop("g7_failures", None)
        save_record(ports, path, rec)
