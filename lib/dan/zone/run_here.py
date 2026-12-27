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
    try:
        child = _spawn(q, ticket, test_args, ports=ports)
    except (RunSlotMissing, ProcessError) as e:
        reason = run_not_started(e)
        with contextlib.suppress(Exception):
            update_job(q, ticket, state="broken", reason=reason, finished=ports.clock.now(),
                       **exit_fields(2, _NO_EXIT), ports=ports)
        return 2
    rc = ports.proc.wait(child)
    job = fault = None
    with contextlib.suppress(Exception):
        job = read_job(q, ticket, ports=ports)
        if job is None or job["state"] in _UNSETTLED:
            fault = run_slot_fault_line(rc, _log_text(q / f"{ticket}.log", ports=ports))
            job = _settle_fault(q, job, rc, fault, ports=ports) if fault else _settle(q, ticket, rc, ports=ports)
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
    return job and update_job(q, job["ticket"], when=job["state"], state="broken", reason=fault,
                              finished=ports.clock.now(), **exit_fields(rc, _NO_EXIT), ports=ports)


def _spawn(q, ticket, test_args, *, ports):
    argv = run_slot_argv([sys.executable, ports.fallback, str(q), ticket, *test_args], ports=ports)
    env = {k: v for k, v in ports.env.items() if k != TICKET}
    env[env_name("CODETEAM_BUILD_JOBS")] = str(ports.build_jobs(read_job(q, ticket, ports=ports)))
    child = ports.proc.start_job(argv, env=env, new_session=True, log=str(q / f"{ticket}.log"))
    record_running_pid(q, ticket, child, ports=ports)
    return child


def _settle(q, ticket, rc, *, ports):
    """Settle the job, only while it is still queued (its claim stalled) or running: a job in any other state, one a
    cancel marked broken included, is returned as read. On a ccjin team (jin_team) settle_ccjin settles it from rc
    alone (SPEC-build-job-exit §3): rc 0 done PASS, 1 done FAIL, and any other exit or a signal broken, with its exit
    and exit_reason kept and the no-verdict reason settle_ccjin gives. Off a ccjin team it settles the job done:
    when the test answered from an existing record (the job log says so, see log_answered)
    and that record says PASS or FAIL, the job settles as the runner's finish_run settles an answered job: the
    record's result and exit, flagged answered; this comes first, since a restamped record is fresh but still answered.
    Otherwise the exit is rc (a kill by signal N is -N, with its killed-by reason in exit_reason), with the record's
    result only when this run wrote the record (its mtime is newer than the claim's record_mtime). A record it cannot
    read leaves the result out, never the settle. The updated job, None when it is gone or changed state meanwhile, or
    STALLED when Q/.lock could not be taken."""
    job = read_job(q, ticket, ports=ports)
    if job is None or job["state"] not in _UNSETTLED:
        return job
    when = job["state"]
    changes = exit_fields(rc, _NO_EXIT)
    if job.get("stopped") is not None:
        return update_job(q, ticket, when=when, state="broken", reason=job.get("reason"),
                          finished=ports.clock.now(), **changes, ports=ports)
    if jin_team(ports.env, ports=ports):
        return settle_ccjin(q, ticket, rc, changes, when=when, ports=ports)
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
        changes["result"] = record.get("result")
    return update_job(q, ticket, when=when, state="done", finished=ports.clock.now(), **changes, ports=ports)


def fallback_child(q, ticket, args, *, ports):
    ports = replace(ports, env={**ports.env, TICKET: ticket})
    record_running_pid(Path(q), ticket, ports.pid, ports=ports)
    rc = exit_on_crash(partial(cmd_test, ports=ports), args, ports.env, ports=ports)
    sys.stdout.flush()
    sys.stderr.flush()
    _settle(Path(q), ticket, rc, ports=ports)
    return rc
