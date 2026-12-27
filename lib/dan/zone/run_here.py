"""Run a job outside the runner when the queue cannot serve it, always under codeteam-slot: in a detached child this
process waits for with a ticket, in a child whose output it passes on without."""
import contextlib
import json
import math
import sys
from dataclasses import replace
from functools import partial
from pathlib import Path

from dan.model.errors import ProcessError
from dan.model.exit_fields import exit_fields
from dan.paths.env_name import env_name
from dan.zone.cmd_test_run import cmd_test
from dan.zone.constants import COULD_NOT_RUN
from dan.zone.exit_on_crash import exit_on_crash
from dan.zone.jin_team import jin_team
from dan.zone.job_claim_marker import job_claim_marker
from dan.zone.print_done import print_done
from dan.zone.print_job_log import print_job_log
from dan.zone.read_job import read_job
from dan.zone.record_running_pid import record_running_pid
from dan.zone.run_slot_argv import run_slot_argv
from dan.zone.run_not_started import run_not_started
from dan.zone.run_slot_fault_line import run_slot_fault_line
from dan.zone.run_slot_missing import RunSlotMissing
from dan.zone.run_on_new_slot import run_on_new_slot
from dan.zone.settle_ccjin import settle_ccjin
from dan.zone.update_job import STALLED, update_job

TICKET = env_name("CODETEAM_BUILDQ_TICKET")


_NO_EXIT = "no exit code was collected"
_UNSETTLED = ("queued", "running")


def run_here(q, ticket, why, test_args, *, ports):
    print(f"zone-tool: build queue unavailable ({why}); running the test here", file=sys.stderr, flush=True)
    if not ticket:
        return run_on_new_slot(test_args, ports=ports)
    marker = job_claim_marker(q, ticket)
    try:
        child = _spawn(q, ticket, test_args, ports=ports)
    except (RunSlotMissing, ProcessError) as e:
        reason = run_not_started(e)
        with contextlib.suppress(Exception):
            update_job(q, ticket, state="broken", reason=reason, finished=ports.clock.now(),
                       **exit_fields(2, _NO_EXIT), ports=ports)
        with contextlib.suppress(OSError):
            ports.files.remove(marker, missing_ok=True)
        return 2
    rc = ports.proc.wait(child)
    job = fault = None
    with contextlib.suppress(Exception):
        job = read_job(q, ticket, ports=ports)
        if job is None or job["state"] in _UNSETTLED:
            fault = run_slot_fault_line(rc, _log_text(q / f"{ticket}.log", ports=ports))
            job = _settle_fault(q, job, rc, fault, ports=ports) if fault else _settle(q, ticket, rc, ports=ports)
        if job is not STALLED:
            ports.files.remove(marker, missing_ok=True)
    if job is None:
        with contextlib.suppress(Exception):
            held = read_job(q, ticket, ports=ports)
            job = held if held is not None and held["state"] not in _UNSETTLED else None
    if job is STALLED:
        print_job_log(q / f"{ticket}.log", ports=ports)
    else:
        print_done(q, job or {"ticket": ticket, "record": None, **exit_fields(rc, _NO_EXIT)}, ports=ports)
    return COULD_NOT_RUN if fault else rc


def _log_text(path, *, ports):
    try:
        return ports.files.read_text(path, errors="replace")
    except OSError:
        return ""


def _settle_fault(q, job, rc, fault, *, ports):
    print(fault, file=sys.stderr, flush=True)
    exits = exit_fields(rc, _NO_EXIT)
    return job and update_job(q, job["ticket"], when=job["state"], if_stopped=exits, state="broken", reason=fault,
                              finished=ports.clock.now(), **exits, ports=ports)


def _spawn(q, ticket, test_args, *, ports):
    argv = run_slot_argv([sys.executable, ports.fallback, str(q), ticket, *test_args], ports=ports)
    env = {k: v for k, v in ports.env.items() if k != TICKET}
    env[env_name("CODETEAM_BUILD_JOBS")] = str(ports.build_jobs(read_job(q, ticket, ports=ports)))
    child = ports.proc.start_job(argv, env=env, new_session=True, log=str(q / f"{ticket}.log"))
    record_running_pid(q, ticket, child, ports=ports)
    return child


def _settle(q, ticket, rc, *, ports):
    job = read_job(q, ticket, ports=ports)
    if job is None or job["state"] not in _UNSETTLED:
        return job
    when = job["state"]
    exits = exit_fields(rc, _NO_EXIT)
    if jin_team(ports.env, ports=ports):
        return settle_ccjin(q, ticket, rc, exits, when=when, ports=ports)
    changes = exits
    path = job.get("record")
    record, fresh = {}, False
    with contextlib.suppress(OSError, ValueError):
        if path:
            record = json.loads(ports.files.read_text(Path(path)))
            fresh = ports.files.info(path).mtime > (job.get("record_mtime") or -math.inf)
    if not isinstance(record, dict):
        record, fresh = {}, False
    if record.get("result") in ("PASS", "FAIL") and ports.rules.log_answered(q / f"{ticket}.log"):
        changes = {**exit_fields(record.get("exit", rc), _NO_EXIT), "result": record["result"], "answered": True}
    elif fresh:
        changes = {**exits, "result": record.get("result")}
    return update_job(q, ticket, when=when, if_stopped=exits, state="done", finished=ports.clock.now(), **changes,
                      ports=ports)


def fallback_child(q, ticket, args, *, ports):
    ports = replace(ports, env={**ports.env, TICKET: ticket}, fallback_ticket=ticket)
    record_running_pid(Path(q), ticket, ports.pid, ports=ports)
    rc = exit_on_crash(partial(cmd_test, ports=ports), args, ports.env, ports=ports)
    sys.stdout.flush()
    sys.stderr.flush()
    if _settle(Path(q), ticket, rc, ports=ports) is not STALLED:
        with contextlib.suppress(OSError):
            ports.files.remove(job_claim_marker(q, ticket), missing_ok=True)
    return rc
