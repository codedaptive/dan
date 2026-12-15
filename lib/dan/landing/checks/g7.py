from __future__ import annotations

import json
from functools import partial

import dan.landing.checks.owners as checks_owners
import dan.landing.checks.receipts as checks_receipts
from dan.failures.integration import step_failed
from dan.landing.folders.guards import require_v55
from dan.manifest.reader import runs_ccjin
from dan.landing.land_files import (
    INTEGRATION_FOLDER,
    LANDING_FILE,
)
from dan.landing.landing.outcomes import step_lines
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import Lock, team_env
from dan.landing.publication.gate import prove_tip
from dan.landing.shared.commands import die, now
from dan.landing.shared.records import save_record
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file

PASSED, FAILED = 0, 3


def cmd_g7_run(ports: LandingPorts, team: Team, a: object) -> None:
    """Run the waiting landing's G7 steps (its record's "g7" list of {"step", "command"}) through step_results in
    team.root / INTEGRATION_FOLDER, with the integration group's team_env: concurrently, except on a team that runs
    ccjin now (runs_ccjin), where they run one after another in the record's order, the check slot's compile step
    first (g7_commands puts it there), and every step still runs. On a ccjin team the compile step
    and `ccjin run` race for cargo's package-cache lock under CARGO_HOME, and ccjin's checks, waiting silent on
    that lock, would trip ccjin's hang rule. Print
    each step as it ends: a passed or skipped step's step_lines; a failed step's (step_failed) outcome line, then every
    line of its output prefixed "  | ", since a check step's error <path>:<line> findings, which land-verdict fail
    --failure needs, can sit before the last 30 lines step_lines prints. Each command is run as recorded: it already
    exports GROUP=integration in its own subshell, and its make zone-test-one submits to the build queue.

    Around the steps, SPEC v5.5 §8 step 3's ccjin rules: before they run, fresh_failed_receipts runs fresh each ccjin
    step's checks whose receipts record failed, broken, or flaky where it does not count, so the steps are answered
    by fresh receipts, not a failed one (a proven receipt still answers; where `ccjin status` cannot be read nothing
    runs fresh); after, rerun_flaky runs once more,
    fresh, the flaky checks of each failed ccjin step, and a step whose checks are then all proven counts as passed.

    On a team that runs ccjin now (runs_ccjin), the steps are worked out again before they run (g7_steps) and saved
    in the record, with its "g7_no_checks" when the landing reaches paths, so a landing that waited across the team's
    move to ccjin runs ccjin's steps, not the zone-tool ones saved when it landed, and land-verdict commits G7's
    receipts; a record marked "g7_check_again" (fail_batch's failed check steps, run once more) keeps its steps. Any
    other team runs the saved steps.

    No landing record: die "g7-run: no landing waits for a verdict". No steps: print "g7-run: no G7 steps wait" and
    exit 0. Otherwise, on every team, the record is marked "g7_started" (now) and saved before any step runs, so
    back-out refuses it from then on (SPEC v5.5 §11). The read, that rework and the save hold the landing lock, which
    land-verdict, land-change and back-out take to rewrite the same record. Once the steps end, the names of the failed steps are saved on the waiting record as
    "g7_failed", and what each failed step failed (g7_test_failures: by ccjin check and test, or the whole step) as
    "g7_failures" (_record_failed, under the lock, keeping "g7_started"; both [] when no step failed), the last line is "g7-run: <p> of <n>
    steps passed" (p counts PASS steps only: a skipped step proves nothing), and the exit is 3 when a step failed, 0
    otherwise. The steps run with
    no landing lock held: they run for tens of minutes, and the verdict takes the lock itself. The folder is never
    made here (integration_folder would make it, under the lock): the landing that waits made it."""
    require_v55(ports, "g7-run", team)
    rec = _landing(ports, team)
    if jin2(team.m):
        ok = prove_tip(ports, team, team.root / INTEGRATION_FOLDER, rec)
        with Lock(ports, team):
            waiting = _read(ports, team)
            if any(rec.get(key) != waiting.get(key) for key in ("time", "position", "g7_started")):
                die(ports, "g7-run: the waiting landing changed; no proof saved", FAILED)
            waiting.pop("g7_tested", None)
            waiting["result_ids"] = rec["result_ids"]
            if ok:
                waiting["g7_tested"] = rec["g7_tested"]
            save_record(ports, team.dir / LANDING_FILE, waiting)
        ports.emit(f"g7-run: {int(ok)} of 1 steps passed", flush=True)
        raise SystemExit(PASSED if ok else FAILED)
    steps = [(s["step"], s["command"]) for s in rec.get("g7", [])]
    if not steps:
        ports.emit("g7-run: no G7 steps wait")
        raise SystemExit(PASSED)
    folder = team.root / INTEGRATION_FOLDER
    checks_receipts.fresh_failed_receipts(ports, team, folder, steps)
    results = checks_receipts.rerun_flaky(
        ports,
        team,
        folder,
        steps,
        step_results(
            ports,
            folder,
            steps,
            team_env(ports, team, "integration"),
            concurrent=not runs_ccjin(team),
            on_result=partial(_print_result, ports),
            keep_text=True,
        ),
    )
    failed = [(name, command) for (name, command), r in zip(steps, results) if step_failed(r["outcome"])]
    failures = [
        entry
        for name, command in failed
        for entry in checks_receipts.g7_test_failures(ports, team, folder, name, command)
    ]
    _record_failed(ports, team, rec, [name for name, _ in failed], failures)
    passed = sum(r["outcome"] == "PASS" for r in results)
    ports.emit(f"g7-run: {passed} of {len(results)} steps passed", flush=True)
    raise SystemExit(FAILED if failed else PASSED)


def _landing(ports: LandingPorts, team: Team) -> dict:
    """The waiting landing's record, read under the landing lock: on a ccjin team, with its G7 steps worked out again,
    except on a record marked "g7_check_again", whose steps are the failed check steps fail_batch chose to run again;
    and, when it has steps, marked "g7_started" (now), which back-out reads to refuse (SPEC v5.5 §11). The record is
    saved when either changed it, before any step runs."""
    with Lock(ports, team):
        rec = _read(ports, team)
        if jin2(team.m):
            for member in rec.get("batch", []):
                member.pop("g6", None)
                member.pop("g8", None)
            for key in (
                "g7",
                "g7_placeless",
                "g7_tested",
                "g7_receipts",
                "g7_no_checks",
                "g7_failed",
                "g7_failures",
                "g7_check_again",
                "g6",
                "g8",
                "result_ids",
            ):
                rec.pop(key, None)
            rec["g7_started"] = now(ports)
            save_record(ports, team.dir / LANDING_FILE, rec)
            return rec
        reworked = runs_ccjin(team) and not rec.get("g7_check_again")
        if reworked:
            checks_owners.g7_steps(ports, team, team.root / INTEGRATION_FOLDER, rec)
        if rec.get("g7"):
            rec["g7_started"] = now(ports)
        if reworked or rec.get("g7"):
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
        die(ports, "g7-run: no landing waits for a verdict")
    return json.loads(ports.files.read_text(path))


def _print_result(ports: LandingPorts, result: dict) -> None:
    """Print one finished step's lines at once, so a long run shows each step as it ends: a failed step with its
    whole output (result["text"], kept by keep_text), not step_lines' last 30 lines."""
    lines = step_lines(result)
    if step_failed(result["outcome"]):
        lines = lines[:1] + [f"  | {line}" for line in result["text"].splitlines()]
    for line in lines:
        ports.emit(line, flush=True)
