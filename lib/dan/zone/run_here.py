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
from dan.zone.read_job import read_job
from dan.zone.record_running_pid import record_running_pid
from dan.zone.run_slot_argv import run_slot_argv
from dan.zone.run_slot_fault import run_slot_fault
from dan.zone.run_slot_missing import RunSlotMissing
from dan.zone.settle_ccjin import settle_ccjin
from dan.zone.update_job import update_job

TICKET = env_name("CODETEAM_BUILDQ_TICKET")


_NO_EXIT = "no exit code was collected"


def run_here(q, ticket, why, test_args, *, ports):
    print(f"zone-tool: build queue unavailable ({why}); running the test here", file=sys.stderr, flush=True)
    if not ticket:
        return _run_unqueued(test_args, ports=ports)
    try:
        child = _spawn(q, ticket, test_args, ports=ports)
    except (RunSlotMissing, ProcessError) as e:
        reason = _not_started(e)
        with contextlib.suppress(Exception):
            update_job(q, ticket, state="broken", reason=reason, finished=ports.clock.now(),
                       **exit_fields(2, _NO_EXIT), ports=ports)
        return 2
    rc = ports.proc.wait(child)
    job = fault = None
    with contextlib.suppress(Exception):
        job = read_job(q, ticket, ports=ports)
        if job is None or job["state"] == "running":
            fault = _slot_fault_line(rc, _log_text(q / f"{ticket}.log", ports=ports))
            job = _settle_fault(q, ticket, rc, fault, ports=ports) if fault else _settle(q, ticket, rc, ports=ports)
    print_done(q, job or {"ticket": ticket, "record": None, **exit_fields(rc, _NO_EXIT)}, ports=ports)
    return COULD_NOT_RUN if fault else rc


def _slot_fault_line(rc, text):
    """zone-tool's line for a fallback run that got no build slot, or None when the run's exit is its own."""
    if (line := run_slot_fault(rc, text)) is None:
        return None
    return f"zone-tool: the fallback run got no build slot (codeteam-slot exited {rc}): {line}; it did not run"


def _not_started(error):
    """Print and return the line for a fallback run that never started: codeteam-slot not found, or no child."""
    line = (str(error) if isinstance(error, RunSlotMissing) else
            f"zone-tool: the fallback run could not start ({error}); it did not run")
    print(line, file=sys.stderr, flush=True)
    return line


def _log_text(path, *, ports):
    try:
        return ports.files.read_text(path, errors="replace")
    except OSError:
        return ""


def _settle_fault(q, ticket, rc, fault, *, ports):
    print(fault, file=sys.stderr, flush=True)
    return update_job(q, ticket, state="broken", reason=fault, finished=ports.clock.now(),
                      **exit_fields(rc, _NO_EXIT), ports=ports)


def _run_unqueued(test_args, *, ports):
    """The test as `zone-tool test` in a slotted child, its output passed on as it comes: its exit, 7 when it got no
    build slot, 2 when codeteam-slot is not found or the child cannot start."""
    sys.stdout.flush()
    sys.stderr.flush()
    try:
        child = ports.proc.start_job(
            run_slot_argv([sys.executable, str(ports.root / "bin/zone-tool"), "test", *test_args], ports=ports),
            cwd=str(ports.cwd), env=ports.env, watch=True)
    except (RunSlotMissing, ProcessError) as e:
        _not_started(e)
        return 2
    errors, more = b"", True
    try:
        while more:
            more, chunks = ports.proc.pump(child, 0.5)
            errors += b"".join(data for stream, data in chunks if stream == 2)
    finally:
        ports.proc.close_output(child)
    rc = ports.proc.wait(child)
    if fault := _slot_fault_line(rc, errors.decode("utf-8", "replace")):
        print(fault, file=sys.stderr, flush=True)
    return COULD_NOT_RUN if fault else rc


def _spawn(q, ticket, test_args, *, ports):
    argv = run_slot_argv([sys.executable, ports.fallback, str(q), ticket, *test_args], ports=ports)
    child = ports.proc.start_job(argv, env={k: v for k, v in ports.env.items() if k != TICKET}, new_session=True,
                                 log=str(q / f"{ticket}.log"))
    record_running_pid(q, ticket, child, ports=ports)
    return child


def _settle(q, ticket, rc, *, ports):
    """Settle the job. On a ccjin team (jin_team) settle_ccjin settles it from rc alone (SPEC-build-job-exit §3): rc 0
    done PASS, 1 done FAIL, and any other exit or a signal broken, with its exit and exit_reason kept and the no-verdict
    reason settle_ccjin gives. Off a ccjin team it settles the job done:
    when the test answered from an existing record (the job log says so, see log_answered)
    and that record says PASS or FAIL, the job settles as the runner's finish_run settles an answered job: the
    record's result and exit, flagged answered; this comes first, since a restamped record is fresh but still answered.
    Otherwise the exit is rc (a kill by signal N is -N, with its killed-by reason in exit_reason), with the record's
    result only when this run wrote the record (its mtime is newer than the claim's record_mtime). A record it cannot
    read leaves the result out, never the settle. The updated job, or None."""
    job = read_job(q, ticket, ports=ports) or {}
    changes = exit_fields(rc, _NO_EXIT)
    if job.get("stopped") is not None:
        return update_job(q, ticket, state="broken", reason=job.get("reason"), finished=ports.clock.now(),
                          **changes, ports=ports)
    if jin_team(ports.env, ports=ports):
        return settle_ccjin(q, ticket, rc, changes, ports=ports)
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
    return update_job(q, ticket, state="done", finished=ports.clock.now(), **changes, ports=ports)


def fallback_child(q, ticket, args, *, ports):
    ports = replace(ports, env={**ports.env, TICKET: ticket})
    record_running_pid(Path(q), ticket, ports.pid, ports=ports)
    rc = exit_on_crash(partial(cmd_test, ports=ports), args, ports.env, ports=ports)
    sys.stdout.flush()
    sys.stderr.flush()
    _settle(Path(q), ticket, rc, ports=ports)
    return rc
