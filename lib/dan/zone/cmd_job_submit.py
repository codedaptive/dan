"""Queue a proof or a local test command."""
import sys
from pathlib import Path

from dan.jin.argv import proof_level
from dan.model.errors import CouldNotRunRefusal, GitError, JinError, LockStall
from dan.zone._zone_dir import _zone_dir
from dan.zone.answer_from_record import answer_from_record
from dan.zone.ccjin_unselected import ccjin_unselected
from dan.zone.ccjin_zone import ccjin_zone
from dan.zone.cmd_test_run import cmd_test
from dan.zone.code_hash import code_hash
from dan.zone.constants import COULD_NOT_RUN, REFUSED
from dan.zone.enqueue import enqueue
from dan.zone.ensure_runner import ensure_runner
from dan.zone.guard_paths import guard_paths
from dan.zone.guard_run import guard_run
from dan.zone.jin_proof_base import jin_proof_base
from dan.zone.jin_team import jin_team
from dan.zone.lane_nameless import lane_nameless
from dan.zone.new_job import new_job
from dan.zone.parse_submit import parse_submit
from dan.zone.pause_until import pause_until
from dan.zone.read_job import read_job
from dan.zone.read_jobs import read_jobs
from dan.zone.record_hit import record_hit
from dan.zone.record_path import record_path
from dan.zone.refused_text import refused_text
from dan.zone.run_dir_group import run_dir_group
from dan.zone.run_fallback import run_fallback
from dan.zone.run_slot_missing import RunSlotMissing
from dan.zone.snapshot import snapshot
from dan.zone.submit_exit import submit_exit
from dan.zone.wait_job import wait_job
from dan.zone.whole_set_refused import whole_set_refused
from dan.zone.widen_request import widen_request
from dan.zone.write_group_key import write_group_key


def _guard_refusal(root, key, tree_hash, joined, *, ports):
    """guard_run's refusal, or a refusal naming the guard file when that file cannot be read."""
    try:
        return guard_run(root, key, tree_hash, joined, ports=ports)
    except (ValueError, OSError) as e:
        p = guard_paths(root, ports=ports)
        if not (str(e).startswith(f"{p}:") if isinstance(e, ValueError) else e.filename == str(p)):
            raise
        reason = f"the test guards' file {p} cannot be read: {e}"
        return (f"zone-test: {refused_text(reason)}\n"
                "Fix or remove the damaged file; any review findings in it go to the coordinator first.")


def _proven(root, *, ports):
    if lane_nameless(ports=ports):
        return False
    try:
        answer = ports.jin.proven(root, level=proof_level(root, ports.env), zone=ccjin_zone(ports=ports), env=ports.env)
    except JinError as error:
        print(error, file=sys.stderr)
        return False
    if answer["exit"] != 0:
        return False
    for line in answer.get("receipts", ()):
        print(line)
    print("zone-test: PASS (exit 0, proven: no job)")
    return True


def cmd_job_submit(args, *, ports):
    o = parse_submit(args, ports=ports)
    deadline = ports.clock.now() + o["wait"] if o["wait"] else None
    root = Path(ports.git.root(str(ports.cwd)))
    if ports.held_ticket is not None and ports.held_ticket(ports.env):
        return cmd_test([*o["flags"], "--", *o["cmd"]], ports=ports)
    use_jin = jin_team(ports.env, ports=ports)
    refusal = None
    if not use_jin:
        ports, key, refusal = run_dir_group(root, o["scope"], o["key"], entry="submit", ports=ports)
        if key != o["key"]:
            write_group_key(o, key)
    test_args = [*o["flags"], "--", *o["cmd"]]
    if not refusal and whole_set_refused(root, o["scope"] or _zone_dir(ports=ports), ports=ports):
        return REFUSED
    if use_jin and ccjin_unselected(root, o["scope"], ports=ports):
        return REFUSED
    widen_request(root, ports.env, ports=ports)
    if use_jin and ports.which("ccjin", path=ports.env.get("PATH", "")) is None:
        print("zone-tool: ccjin is not on PATH, so the runner cannot start ccjin prove", file=sys.stderr)
        return 2
    if use_jin:
        try:
            o["jin_base"] = jin_proof_base(root, ports=ports)
        except (GitError, OSError, ValueError) as error:
            print(f"ccjin comparison base unavailable: {error}", file=sys.stderr)
            return REFUSED
    # proven has no --base. Only prove can check a managed work order's changes.
    if use_jin and not o["jin_base"] and _proven(root, ports=ports):
        return 0
    return _submit(root, o, test_args, deadline, use_jin, refusal, ports=ports)


def _submit(root, o, test_args, deadline, use_jin, dir_refusal, *, ports):
    if use_jin:
        tree_hash = None
    elif not dir_refusal and (o["cached"] or o["single"]):
        hit, _, before, _, _ = record_hit(root, o["key"], o["salt"], o["scope"], " ".join(o["cmd"]), ports=ports)
        if hit:
            answer_from_record(root, o["key"], hit, before, ports=ports)
            return (0 if hit["result"] == "PASS" else 1) if o["wait"] is not None else 0
        tree_hash = before
    else:
        tree_hash = code_hash(root, None, snapshot(root, ports=ports), ports=ports)
    q = ports.queue
    joined = any(j["kind"] == "run" and j["state"] in ("queued", "running") and j["worktree"] == str(root)
                 and j["key"] == o["key"] and j["command"] == o["cmd"] for j in read_jobs(q, ports=ports)) if ports.files.exists(q) else False
    try:
        refusal = _guard_refusal(root, o["key"], tree_hash, joined, ports=ports)
    except RunSlotMissing as e:
        print(e, file=sys.stderr)
        return 2
    if refusal:
        print(refusal, flush=True)
        return COULD_NOT_RUN if isinstance(refusal, CouldNotRunRefusal) else REFUSED
    return _queue_job(root, o, test_args, deadline, use_jin, ports=ports)


def _queue_job(root, o, test_args, deadline, use_jin, *, ports):
    q = ports.queue
    record = str(record_path(root, o["key"]))
    ticket = why = None
    try:
        ticket, written = enqueue(q, new_job(root, o, ports=ports), o["single"], ports=ports, prove=use_jin)
        why = ensure_runner(q, deadline=deadline, ports=ports) if written else None
    except LockStall as e:
        ports.rules.lock_wait_fault(ports, e, tool="zone-tool", purpose="queue the job",
                                    job=None,
                                    outcome="the test runs here without a job")
        why = f"the queue failed: {type(e).__name__}: {e}"
    except Exception as e:
        why = f"the queue failed: {type(e).__name__}: {e}"
    if why and (not use_jin or ticket is None):
        here = run_fallback(q, ticket, why, record, test_args, o["wait"], deadline=deadline, ports=ports)
        if here == 4 and ticket is not None:
            _clear_submitter(q, ticket, ports=ports)
        if here is not None:
            return here
    if o["wait"] is None:
        print(ticket)
        return 0
    return _wait_for_submission(q, ticket, o["wait"], record, test_args, deadline, use_jin, ports=ports)


def _clear_submitter(q, ticket, *, ports):
    try:
        with ports.rules.queue_lock(ports, q, ticket):
            job = read_job(q, ticket, ports=ports)
            if job is not None and job["state"] == "queued" and job.get("submitter") == ports.pid:
                job["submitter"] = None
                ports.rules.store_job(ports, q, ticket, job)
    except LockStall as e:
        ports.rules.lock_wait_fault(ports, e, tool="zone-tool", purpose=f"clear the submitter of job {ticket}",
                                    job=read_job(q, ticket, ports=ports),
                                    outcome="the job keeps its submitter")


def _wait_for_submission(q, ticket, wait, record, test_args, deadline, use_jin, *, ports):
    while True:
        code, job = wait_job(q, ticket, wait, runs_here=not use_jin, deadline=deadline, ports=ports)
        here = run_fallback(q, ticket, "the runner is not responding", record, test_args, wait,
                            deadline=deadline, ports=ports) if code is None else None
        if 4 in (code, here):
            _clear_submitter(q, ticket, ports=ports)
        if code is not None:
            return submit_exit(code, job, ports.env, ports=ports)
        if here is not None:
            return here
        pause_until(deadline, ports=ports)
