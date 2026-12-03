"""zone-tool job submit: queue `zone-tool test` for a class, or answer from a record (on a ccjin team, from receipts)."""
import os
import time

from zone_tool._zone_dir import _zone_dir
from zone_tool.answer_from_record import answer_from_record
from zone_tool.ccjin_all_proven import ccjin_all_proven
from zone_tool.cmd_test_run import COULD_NOT_RUN, REFUSED, cmd_test
from zone_tool.code_hash import code_hash
from zone_tool.could_not_run_refusal import CouldNotRunRefusal
from zone_tool.enqueue import enqueue
from zone_tool.ensure_runner import ensure_runner
from zone_tool.git_dir import git_dir
from zone_tool.guard_file import GUARD_FILE
from zone_tool.guard_run import guard_run
from zone_tool.jin_team import jin_team
from zone_tool.new_job import new_job
from zone_tool.parse_submit import parse_submit
from zone_tool.queue_dir import queue_dir
from zone_tool.read_jobs import read_jobs
from zone_tool.record_hit import record_hit
from zone_tool.record_path import record_path
from zone_tool.run_fallback import run_fallback
from zone_tool.skipped_line import skipped_line
from zone_tool.snapshot import snapshot
from zone_tool.stale_folder import stale_folder
from zone_tool.submit_exit import submit_exit
from zone_tool.top import top
from zone_tool.wait_job import wait_job
from zone_tool.whole_set_refused import whole_set_refused
from zone_tool.widen_once import widen_once


def _guard_refusal(root, key, tree_hash, joined):
    """guard_run's refusal, or a refusal naming the guard file when that file cannot be read.

    Only the guard file's own errors are caught: a ValueError _guards_load_strict raises with the path as its prefix,
    or an OSError on exactly that path (the lock file beside it shares the path as a prefix, so a startswith test on
    the filename would wrongly match it)."""
    try:
        return guard_run(root, key, tree_hash, joined)
    except (ValueError, OSError) as e:
        p = git_dir(root) / GUARD_FILE
        if not (str(e).startswith(f"{p}:") if isinstance(e, ValueError) else e.filename == str(p)):
            raise
        return (f"zone-test: REFUSED: the test guards' file {p} cannot be read: {e}\n"
                "Fix or remove the damaged file; any review findings in it go to the coordinator first.")


def cmd_job_submit(args):
    """zone-tool job submit --class C [--wait SECONDS|auto] [--key T] [--salt T] [--scope DIR] [--timeout S]
    [--cached] [--single] -- <command>

    Queue `zone-tool test` with these options for the class C. Prints the ticket and returns; with --wait waits
    like `job wait` (0: no limit; auto: wait_seconds) and exits 0 when the test passed, 1 when it ran and did
    not, 4 still waiting, 3 broken (also when the job's process is gone and the queue still shows it running, unless
    a fresh record answers a job with a pid: answer_gone_job gives 0, or 1 for a FAIL record, by submit_exit),
    except that on a ccjin team a job that settled broken with exit 8 (no check to run) exits 8 (submit_exit): a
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
    runs here, answered from receipts, with no job and no guard; otherwise the guards (guard_run) and the queue go on
    as below. ccjin_all_proven's status is bounded (CODETEAM_CCJIN_STATUS_WAIT): a status that does not answer in time
    is not proven, so the job is queued.
    Inside a running job (CODETEAM_BUILDQ_TICKET, also set for a fallback run's test) the test just runs here.
    Otherwise a stale jj folder (stale_folder) prints its refusal and exits 5 (REFUSED) first: nothing is widened,
    no record answers and nothing is queued, with or without --cached, --single and --wait (under the team's
    auto-update-stale the widen's sparse change would update a stale folder, leaving an edit jj has not seen only in
    a divergent commit). Next, a request folder's non-unit-group run of a folder or the lane's whole set
    (whole_set_refused, on --scope DIR, else the lane's zone) prints its REFUSED line and exits 5 the same way. Else the
    request folder is widened (widen_once; a jj folder only when widen_needed says so: no widen record yet, its own
    files changed since the last widen, or either cannot be read), so the record (or ccjin's status) and the run see
    the widened tree.
    --timeout S and --timeout=S pass through unchanged and have no effect since v5.2.
    Exits 5 (REFUSED) on any guard refusal but one: a type-check that could not run (CouldNotRunRefusal) exits 7
    (COULD_NOT_RUN). A damaged or unreadable guard file is a refusal that exits 5: it names the file
    and leaves it unchanged; when the file is found damaged at submit, no check runs."""
    return skipped_line(_submit(args), os.environ)


def _submit(args):
    """cmd_job_submit's exit, before skipped_line."""
    o = parse_submit(args)
    deadline = time.time() + o["wait"] if o["wait"] else None
    test_args = [*o["flags"], "--", *o["cmd"]]
    if os.environ.get("CODETEAM_BUILDQ_TICKET"):
        return cmd_test(test_args)
    root = top()
    if stale := stale_folder(root, os.environ):
        print(stale, flush=True)
        return REFUSED
    if whole_set_refused(root, o["scope"] or _zone_dir()):
        return REFUSED
    # The request folder is widened here, before its tests run; a jj folder whose widen record matches its own files,
    # both readable, is left as it is.
    widen_once(root, os.environ)
    if jin_team(os.environ):
        if ccjin_all_proven(root, o["scope"]):
            return cmd_test(test_args)
        tree_hash = None                # guard_run runs no type check on a ccjin team, so it reads no tree hash
    elif o["cached"] or o["single"]:
        hit, _, before, _, _ = record_hit(root, o["key"], o["salt"], o["scope"], " ".join(o["cmd"]))
        if hit:
            answer_from_record(root, o["key"], hit, before)
            return (0 if hit["result"] == "PASS" else 1) if o["wait"] is not None else 0
        tree_hash = before
    else:
        tree_hash = code_hash(root, None, snapshot(root))
    q = queue_dir()
    joined = any(j["kind"] == "run" and j["state"] in ("queued", "running") and j["worktree"] == str(root)
                 and j["key"] == o["key"] and j["command"] == o["cmd"] for j in read_jobs(q)) if q.exists() else False
    refusal = _guard_refusal(root, o["key"], tree_hash, joined)
    if refusal:
        print(refusal, flush=True)
        return COULD_NOT_RUN if isinstance(refusal, CouldNotRunRefusal) else REFUSED
    record = str(record_path(root, o["key"]))
    ticket = why = None
    try:
        ticket, written = enqueue(q, new_job(root, o), o["single"])
        why = ensure_runner(q, deadline=deadline) if written else None
    except Exception as e:
        why = f"the queue failed: {type(e).__name__}: {e}"
    if why and (here := run_fallback(q, ticket, why, record, test_args, o["wait"], deadline=deadline)) is not None:
        return here
    if o["wait"] is None:
        print(ticket)
        return 0
    code, job = wait_job(q, ticket, o["wait"], runs_here=True, deadline=deadline)
    while code is None:
        if (here := run_fallback(q, ticket, "the runner is not responding", record, test_args, o["wait"],
                                  deadline=deadline)) is not None:
            return here
        code, job = wait_job(q, ticket, o["wait"], runs_here=True, deadline=deadline)
    return submit_exit(code, job, os.environ)
