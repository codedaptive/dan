import signal
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import partial
from pathlib import Path

import dan.timefmt.build_seconds as codeteam_step_timing
from dan.failures.integration import step_failed
from dan.landing.landing.outcomes import (
    queued_seconds,
    step_lines,
    step_outcome,
    stopped_by,
)
from dan.landing.landing.step_verdict import step_verdict
from dan.landing.shared.commands import strict_text
from dan.landing.shared.slot_run import SlotRun
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.review.attribution import COULD_NOT_RUN
from dan.testsel.records import record_paths


def step_results(
    ports: LandingPorts,
    tree: str | Path,
    steps: list[tuple[str, str]],
    env: dict[str, str],
    *,
    concurrent: bool = True,
    on_result: Callable[[dict], None] | None = None,
    keep_text: bool = False,
    group: str | None = None,
) -> list[dict]:
    """Run every step, concurrently by default, and time each through its output closing: "seconds", and "start"
    and "end" in epoch seconds to 0.1 (D564). A step whose output names zone-test records carries their paths as
    "records" (record_paths, D554). zone-tool's own run of the step's jobs is "ran" (R-35) and the build within it
    "build" (D585), each when the output gives it (step_timing). Slot wait adds to "queued" and slot run time
    supplies "ran" when zone-tool gives none. keep_text keeps each
    step's whole output under "text" (Stage 5 saves a failing step's log from it). A failed step (step_failed)
    whose output says the machine stopped it carries "stopped_by" (D402, D406). Given a group, each result carries
    it as "group" (D486)."""
    if not steps:
        return []

    def start(command):
        return ports.proc.start_job(["/bin/sh", "-c", command], cwd=tree, env=env, new_session=True)

    procs = ((name, ports.clock.now(), start(cmd)) for name, cmd in steps)

    def finish(job):
        name, started, pid = job
        output = ports.proc.read_output(pid)
        code = ports.proc.wait(pid)
        text = strict_text(output)
        ended = ports.clock.now()
        outcome = step_outcome(ports, code, text)
        result = {
            "name": name,
            "outcome": outcome,
            "seconds": ended - started,
            "start": round(started, 1),
            "end": round(ended, 1),
            "tail": text.splitlines()[-30:],
        } | ({"group": group} if group is not None else {})
        if (verdict := step_verdict(ports, outcome, text)) != outcome:
            result["verdict"] = verdict
        if paths := record_paths(text):
            result["records"] = paths
        if (waited := queued_seconds(text)) is not None:
            result["queued"] = waited
        result |= codeteam_step_timing.step_timing(text)
        if timing := SlotRun.times(text):
            result["queued"] = result.get("queued", 0) + timing["queued"]
            result.setdefault("ran", timing["ran"])
        if outcome == "QUEUE FAULT":
            stopped = SlotRun.stopped(code, text)
            if stopped:
                result["slot_stopped"] = True
            result["tail"].append(f"{COULD_NOT_RUN} {SlotRun.label(SlotRun.fault(code, text), stopped)}")
        elif kind := stopped_by(outcome, text):
            result["stopped_by"] = kind
        return result | {"text": text} if keep_text else result

    if not concurrent:
        return ports.serial_results(procs, finish, on_result, partial(stop_steps, ports))
    procs = list(procs)
    with ThreadPoolExecutor(max_workers=len(procs)) as pool:
        futures = [pool.submit(finish, proc) for proc in procs]
        try:
            for future in as_completed(futures):
                if on_result is not None:
                    on_result(future.result())
        except BaseException:
            stop_steps(ports, procs)
            raise
        return [future.result() for future in futures]


def no_check_judge(
    ports: LandingPorts,
    team: Team,
    zone_of: Callable[[str], str | None],
    files: Callable[[], list[str]],
    then: Callable[[dict], None] | None = None,
) -> Callable[[dict], None]:
    """An on_result for step_results that judges a step which selected no check (step_outcome's SKIPPED) by the zone
    it tests (SPEC-build-job-exit §3 item 4): when that zone holds an integration test file (zone_integration_tests),
    its tests ran under no check, so the step is a FAIL, its tail ending with a line naming the zone and its first
    integration test file in path order. A step for a zone with no integration test file (unit or validation tests
    only, or none), or one zone_of (step name -> zone) gives no zone, stays SKIPPED.
    files gives the tested tree's paths; it is read once, at the first SKIPPED step with a zone. step_results hands
    on_result the result it returns, so run_steps and the stage records read the judged outcome. Each result then
    goes to then, when given."""
    listed: list[str] | None = None

    def judge(result: dict) -> None:
        nonlocal listed
        zone = zone_of(result["name"])
        if zone is not None and result["outcome"] == "SKIPPED":
            listed = files() if listed is None else listed
            if tests := ports.zone_integration_tests(team, zone, listed):
                result["outcome"] = "FAIL"
                result["tail"] = [
                    *result["tail"],
                    f"{zone} holds test file {tests[0]} and its step selected no "
                    "check: the zone needs a zone check for its tests",
                ]
        if then is not None:
            then(result)

    return judge


def stop_steps(ports: LandingPorts, procs) -> None:
    """Stop the steps still running, each its whole process group (they start in their own sessions), when the run is
    interrupted: a land stopped by SIGTERM or Ctrl-C (Orc-Moot #4053, D382). A step's queued build job is the build
    queue's and is left to it."""
    for _, _, pid in procs:
        try:
            if ports.proc.pid_alive(pid):
                ports.proc.signal(pid, signal.SIGTERM, group=True)
        except ProcessError:
            # Another reader may already have collected this child.
            continue


def run_steps(
    ports: LandingPorts,
    tree: str | Path,
    steps: list[tuple[str, str]],
    env: dict[str, str],
    *,
    concurrent: bool = True,
    on_result: Callable[[dict], None] | None = None,
) -> tuple[bool, list[str]]:
    """Run every step without a time limit, concurrently by default; a failed step (step_failed) fails the batch, a
    SKIPPED one does not, unless on_result (no_check_judge) has made it a FAIL."""
    results = step_results(ports, tree, steps, env, concurrent=concurrent, on_result=on_result)
    return (
        not any(step_failed(result["outcome"]) for result in results),
        [line for result in results for line in step_lines(result)],
    )
