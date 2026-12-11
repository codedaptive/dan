"""Run a job here when the runner cannot, once no live job it sees holds its worktree and port (SPEC.md)."""
import time

from zone_tool.claim_fallback import claim_fallback
from zone_tool.pause_until import pause_until
from zone_tool.print_waiting import print_waiting
from zone_tool.read_job import read_job
from zone_tool.run_here import run_here

TREE_BUSY = ("WAITING: the runner is not responding and a job is running in this worktree; "
             "waiting for it before running here")
STAYS_QUEUED = ("QUEUED: the runner is not responding and a job is running in this worktree; "
                "the job stays queued for the runner")


def run_fallback(q, ticket, why, record, test_args, max_s, deadline):
    """Claim the job (claim_fallback) and run it without the runner (run_here: in a detached child this process
    waits for), returning the test's exit code; with no ticket (the queue failed) it runs in this process at once.
    While a live job it sees holds the worktree, print TREE_BUSY once and try again every CODETEAM_BUILDQ_TICK, the
    last sleep cut at the deadline (epoch seconds; None: no limit), then print where the job stands and return 4. The
    deadline bounds the wait only: a claimed job runs to completion.
    None, the job left to the runner: the runner started it first, or max_s is None (no --wait given) and the tree
    is busy, which prints STAYS_QUEUED once since nothing waits."""
    claimed = ticket is None or claim_fallback(q, ticket, why, record)
    if claimed is None:
        print(TREE_BUSY if max_s is not None else STAYS_QUEUED, flush=True)
    while claimed is None:
        if max_s is None:
            return None
        if deadline and time.time() >= deadline:
            print_waiting(q, read_job(q, ticket))
            return 4
        pause_until(deadline)
        claimed = claim_fallback(q, ticket, why, record)
    return run_here(q, ticket, why, test_args) if claimed else None
