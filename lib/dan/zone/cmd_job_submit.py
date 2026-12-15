"""zone-tool job submit: queue `zone-tool test` for a class, or answer from a record (on a ccjin team, from receipts)."""
import sys
from pathlib import Path

from dan.model.errors import CouldNotRunRefusal
from dan.zone._zone_dir import _zone_dir
from dan.zone.answer_from_record import answer_from_record
from dan.zone.ccjin_all_proven import ccjin_all_proven
from dan.zone.ccjin_nested import RUN_ROOT, inside_run
from dan.zone.cmd_test_run import cmd_test
from dan.zone.code_hash import code_hash
from dan.zone.constants import COULD_NOT_RUN, REFUSED
from dan.zone.enqueue import enqueue
from dan.zone.ensure_runner import ensure_runner
from dan.zone.guard_file import GUARD_FILE
from dan.zone.guard_run import guard_run
from dan.zone.jin_team import jin_version
from dan.zone.new_job import new_job
from dan.zone.parse_submit import parse_submit
from dan.zone.read_jobs import read_jobs
from dan.zone.record_hit import record_hit
from dan.zone.record_path import record_path
from dan.zone.run_fallback import run_fallback
from dan.zone.skipped_line import skipped_line
from dan.zone.snapshot import snapshot
from dan.zone.submit_exit import submit_exit
from dan.zone.wait_job import wait_job
from dan.zone.whole_set_refused import whole_set_refused
from dan.zone.widen_request import widen_request


def _guard_refusal(root, key, tree_hash, joined, *, ports):
    """guard_run's refusal, or a refusal naming the guard file when that file cannot be read.

    Only the guard file's own errors are caught: a ValueError _guards_load_strict raises with the path as its prefix,
    or an OSError on exactly that path (the lock file beside it shares the path as a prefix, so a startswith test on
    the filename would wrongly match it)."""
    try:
        return guard_run(root, key, tree_hash, joined, ports=ports)
    except (ValueError, OSError) as e:
        p = Path(ports.git.git_dir(str(root))) / GUARD_FILE
        if not (str(e).startswith(f"{p}:") if isinstance(e, ValueError) else e.filename == str(p)):
            raise
        return (f"zone-test: REFUSED: the test guards' file {p} cannot be read: {e}\n"
                "Fix or remove the damaged file; any review findings in it go to the coordinator first.")


def cmd_job_submit(args, *, ports):
    """zone-tool job submit --class C [--wait SECONDS|auto] [--key T] [--salt T] [--scope DIR] [--timeout S]
    [--cached] [--single] -- <command>

    Jin 2 requires cjin on the job PATH. Only the runner can take a queued proof.
    For other teams queue `zone-tool test` with these options for the class C. Prints the ticket and returns; with --wait waits
    like `job wait` (0: no limit; auto: wait_seconds) and exits 0 when the test passed, 1 when it ran and did
    not, 4 still waiting, 3 broken (also when the job's process is gone and the queue still shows it running, unless
    a fresh record answers a job with a pid: answer_gone_job gives 0, or 1 for a FAIL record, by submit_exit),
    except that on a Jin 1 team a job that settled broken with exit 8 (no check to run) exits 8 (submit_exit): a
    caller reading this exit, such as the landing tool's step_outcome, records the step skipped. A run in place
    (a fallback run, or the ccjin_all_proven answer below) returns the test's own exit, which on a ccjin team can
    also be 2 (no verdict) or 8 (no check to run). Whenever it exits 8 on a ccjin team, by any of these paths,
    zone-tool itself prints `zone-test: SKIPPED (no check at this level)` as its last line (skipped_line), for a
    caller of `make zone-test-one`, where make exits 2. When the runner stops beating while the job is queued, or cannot
    start at the submit or in a wait with no limit (--wait 0; with a deadline the wait goes on restarting it), the
    test runs without the runner (run_fallback: in a detached child that finishes and settles the job even if this
    client is killed; in this client when no child can start), once no live job it sees holds its worktree and port:
    with --wait it waits for that job until the call's one deadline, --wait seconds after the submit (starting the
    runner and waiting on it count against it; a claimed job still runs to completion), without --wait a QUEUED line
    and the ticket are printed and the job stays queued.
    A record that answers --cached or --single is printed as `zone-tool test` prints it, with no job. On a ccjin team
    (jin_team) no record answers: when ccjin proves every check the run selects (ccjin_all_proven), `zone-tool test`
    runs here, answered from receipts, with no job and no guard; otherwise the queue goes on as below, and no guard
    (guard_run: type check, whole-rerun lock or budget of whole runs) refuses the run.
    Inside a running job the test runs here. A Jin 1 child inherits this shortcut only in the parent's tree,
    including when the parent ran without a queue ticket.
    Otherwise a request folder's non-unit-group run of a folder or the lane's whole set (whole_set_refused, on --scope
    DIR, else the lane's zone) prints its REFUSED line and exits 5 first: nothing is widened, no record answers and
    nothing is queued, with or without --cached, --single and --wait. Else, before the record (or ccjin's status) and
    the run read the tree, the folder is handed to widen_request(root, environ);
    that shared seam's own rules decide whether it is widened.
    --timeout S and --timeout=S pass through unchanged and have no effect since v5.2.
    Exits 5 (REFUSED) on any guard refusal but one: a type-check that could not run (CouldNotRunRefusal) exits 7
    (COULD_NOT_RUN). A damaged or unreadable guard file is a refusal that exits 5: it names the file
    and leaves it unchanged; when the file is found damaged at submit, no check runs."""
    return skipped_line(_submit(args, ports=ports), ports.env, ports=ports)


def _submit(args, *, ports):
    """cmd_job_submit's exit, before skipped_line."""
    o = parse_submit(args, ports=ports)
    deadline = ports.clock.now() + o["wait"] if o["wait"] else None
    test_args = [*o["flags"], "--", *o["cmd"]]
    root = Path(ports.git.root(str(ports.cwd)))
    if inside_run(root, ports=ports) or (ports.env.get("CODETEAM_BUILDQ_TICKET") and not ports.env.get(RUN_ROOT)):
        return cmd_test(test_args, ports=ports)
    if whole_set_refused(root, o["scope"] or _zone_dir(ports=ports), ports=ports):
        return REFUSED
    # The folder goes to widen_request before the record and the run read the tree;
    # widen_request's own rules decide whether anything changes.
    widen_request(root, ports.env, ports=ports)
    version = jin_version(ports.env, ports=ports)
    if version == 2 and ports.which("cjin", path=ports.env.get("PATH", "")) is None:
        print("zone-tool: cjin is not on PATH, so the runner cannot start cjin prove", file=sys.stderr)
        return 2
    if version:
        if version == 1 and ccjin_all_proven(root, o["scope"], ports=ports):
            return cmd_test(test_args, ports=ports)
        tree_hash = None                # guard_run runs no type check on a ccjin team, so it reads no tree hash
    elif o["cached"] or o["single"]:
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
    refusal = _guard_refusal(root, o["key"], tree_hash, joined, ports=ports)
    if refusal:
        print(refusal, flush=True)
        return COULD_NOT_RUN if isinstance(refusal, CouldNotRunRefusal) else REFUSED
    record = str(record_path(root, o["key"]))
    ticket = why = None
    try:
        ticket, written = enqueue(q, new_job(root, o, ports=ports), o["single"], ports=ports)
        why = ensure_runner(q, deadline=deadline, ports=ports) if written else None
    except Exception as e:
        why = f"the queue failed: {type(e).__name__}: {e}"
    if why and (version != 2 or ticket is None):
        here = run_fallback(q, ticket, why, record, test_args, o["wait"], deadline=deadline, ports=ports)
        if here is not None:
            return here
    if o["wait"] is None:
        print(ticket)
        return 0
    while True:
        code, job = wait_job(q, ticket, o["wait"], runs_here=version != 2, deadline=deadline, ports=ports)
        if code is not None:
            return submit_exit(code, job, ports.env, ports=ports)
        here = run_fallback(q, ticket, "the runner is not responding", record, test_args, o["wait"],
                            deadline=deadline, ports=ports)
        if here is not None:
            return here
