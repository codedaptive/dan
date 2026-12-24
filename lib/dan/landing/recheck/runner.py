import json

from dan.landing.queue.followups import step_owner
from dan.landing.queue.timing import is_test_step
from dan.landing.recheck.findings import apply_recheck_findings, compile_step_owner
from dan.landing.recheck.journal import (
    complete_recheck,
    pending_recheck,
    read_recheck,
    recheck_checkout_notice,
)
from dan.landing.recheck.mark_unproven import mark_unproven
from dan.landing.recheck.results import (
    CheckoutFailed,
    integration_result,
    itest_checkout,
    recheck_result,
)
from dan.landing.review.records import landed_rec
from dan.landing.review.reports import halted
from dan.landing.shared.commands import git, now
from dan.landing.shared.migration import runner_unmoved
from dan.landing.validation.findings import validation_zone
from dan.landing.validation.services import runner_restart
from dan.landing.validation.stages import stage_admit
from dan.landing.validation.tool_fault_notice import tool_fault_notice
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.review.attribution import recheck_owner, step_zone
from dan.review.recheck import batch_row, recheck_batch


def recheck_one(team, rows: list[dict], *, ports: LandingPorts) -> dict:
    """Recheck a batch of pending rows once, at the newest row's landing commit, running integration tests only after
    compilation passes. A pending move row comes alone and is rechecked as its own row; any other batch is rechecked
    as one row with the unions of its rows' zones, files, overlapping work orders and sets (batch_row, D553).

    A recheck whose checkout fails leaves every row pending and is tried again; its first failure is recorded on the
    newest row and told once (codeteam-jj #4022, D371: a recheck that ran nothing is not done). Move rechecks also
    stay pending on findings errors, so under v5.4 Stage 6 cannot bypass the move's outcome; ordinary rechecks complete on those.
    Test steps whose run intervals' union (waits excluded) is over the limit are flagged on the result, pass or fail;
    the flag opens a follow-up only when a work order the recheck covers had Stage 2 tests over the limit, else the
    orchestrator's NOTE says it was load (recheck_slow_report); the recheck goes on (R-26, D564, D566). A new finding
    goes to the owner row's landed zone (recheck_owner; a move row's, the failing test's validation zone, as
    zone/docs/INTERFACE.md documents for migration move rows), except that a failing compile step's, outside a move
    recheck, goes to fix_forward_owner's zone for the folder it compiled, orc when no zone holds it or two tie
    (compile_step_owner). Every row completes with the result's time.
    """
    row = rows[0] if rows[0].get("move") else batch_row(rows)
    started = ports.clock.now()
    result = ports.recheck_at(ports.itest_lock(team.dir), lambda: itest_checkout(team, row["M"], ports=ports),
                        lambda tree: recheck_result(team, tree, row, ports=ports), CheckoutFailed,
                        lambda ex: integration_result(row, [], now(ports)) | {"checkout": "failed", "error": ex.error,
                                                                         "set": row.get("set") or [row["wo"]]})
    if result.get("result") == "unproven":
        tool_fault_notice(ports, team, row["M"], result["detail"], tool="Jin", program="ccjin",
                          folder=str(team.dir / "itest"), minutes_lost=(ports.clock.now() - started) / 60)
        mark_unproven(team, rows, ports=ports)
        return result
    failed = result.get("checkout") == "failed"
    if not failed or recheck_checkout_notice(team, rows[-1], result, ports=ports):
        stored = {k: result[k] for k in ("time", "M", "wo", "result_ids") if k in result} if jin2(team.m) else result
        ports.files.append(team.dir / "integration-results.jsonl", json.dumps(stored) + "\n")
    if failed:
        return result
    if not jin2(team.m):
        ports.recheck_slow_report(team, result.get("slow_tests"), row)
    owner = recheck_owner(rows, row, lambda name: step_zone(name, is_test_step, lambda n: step_owner(team, n, ports=ports)),
                          lambda wo: landed_rec(team, wo, ports=ports), lambda name: validation_zone(ports, team, name))
    if not row.get("move"):
        owner = compile_step_owner(team, owner, ports=ports)
    try:
        apply_recheck_findings(team, row, owner, result["tests"], result["time"], ports=ports)
    except Exception as ex:
        team.log({"time": now(ports), "wos": row.get("batch") or [row["wo"]],
                  "recheck_findings_error": f"{type(ex).__name__}: {ex}"})
        if row.get("move"):
            return result
    for each in rows:
        complete_recheck(team, each, result["time"], ports=ports, result_ids=result.get("result_ids"))
    return result


def run_recheck_tick(team, rows: list[dict], *, ports: LandingPorts) -> tuple | None:
    name = f"{', '.join(row['wo'] for row in rows)} at M {rows[-1]['M'][:10]}"
    with stage_admit(ports, "Stage 5", f"recheck of {name}"):
        started = ports.clock.now()
        result = recheck_one(team, rows, ports=ports)
    if result.get("checkout") == "failed" or result.get("result") == "unproven":
        return None
    if rows[0].get("move") and any(row.get("move") and "done" not in row for row in read_recheck(team, ports=ports)):
        return None
    return started, lambda: f"Stage 5 recheck of {name}"


def recheck_ready(team, *, ports: LandingPorts) -> list[dict] | None:
    """The rows the next recheck runs (recheck_batch: a pending move row alone, else every pending row at or behind
    the newest pending landing commit on git's history), or None when nothing is pending or the runner must wait."""
    if halted(team, ports=ports) or runner_unmoved(ports, team, "recheck-run"):
        return None
    rows = read_recheck(team, ports=ports)
    if pending_recheck(rows) is None:
        return None
    batch = recheck_batch(rows, lambda newest, M: git(ports, team.repo, "merge-base", "--is-ancestor", M, newest,
                                                      check=False).returncode == 0)
    if all(rows[i].get("unproven", 0) >= 2 for i in batch):
        return None
    return [rows[i] for i in batch]


def cmd_recheck_run(team, a, *, ports: LandingPorts) -> None:
    ports.line_buffered_stdout()
    token = ports.files.lock(team.dir / "recheck-run.lock", timeout=0, mode=0o666, truncate=True)
    if token is None:
        print("a recheck runner is already running")
        return
    try:
        while True:
            if runner_restart(ports, team, "recheck-run"):
                return
            job = None
            rows = recheck_ready(team, ports=ports)
            if rows is not None:
                if runner_restart(ports, team, "recheck-run"):
                    return
                job = run_recheck_tick(team, rows, ports=ports)
            if runner_restart(ports, team, "recheck-run", job):
                return
            if a.once:
                return
            if job is None:
                ports.clock.sleep(int(team.c("poll_s", 15)))
    finally:
        ports.files.unlock(token)
