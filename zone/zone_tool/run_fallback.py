"""Run a job here when the runner cannot, once no live job holds its worktree and port."""
import time

from zone_tool.claim_fallback import claim_fallback
from zone_tool.env_seconds import env_seconds
from zone_tool.print_waiting import print_waiting
from zone_tool.read_job import read_job
from zone_tool.run_here import run_here

TREE_BUSY = ("WAITING: the runner is not responding and a job is running in this worktree; "
             "waiting for it before running here")
STAYS_QUEUED = ("QUEUED: the runner is not responding and a job is running in this worktree; "
                "the job stays queued for the runner")


def run_fallback(q, ticket, why, record, test_args, max_s, deadline=None):
    """Claim the job (claim_fallback) and run it here (run_here), returning the test's exit code; with no ticket
    (the queue failed) it runs here at once. While a live job holds the worktree, print TREE_BUSY once and try
    again every CODETEAM_BUILDQ_TICK until the deadline (epoch seconds) when one is given, else until max_s
    seconds pass (0: no limit), then print where the job stands and return 4. The limit bounds the wait only: a
    claimed job runs to completion. None, the job left to the runner: the runner started it first, or max_s is
    None (no --wait) and the tree is busy, which prints STAYS_QUEUED once since nothing waits."""
    if deadline is None:
        deadline = time.time() + max_s if max_s else None
    claimed = ticket is None or claim_fallback(q, ticket, why, record)
    if claimed is None:
        print(TREE_BUSY if max_s is not None else STAYS_QUEUED, flush=True)
    while claimed is None:
        if max_s is None:
            return None
        if deadline and time.time() >= deadline:
            print_waiting(q, read_job(q, ticket))
            return 4
        time.sleep(env_seconds("CODETEAM_BUILDQ_TICK", 1))
        claimed = claim_fallback(q, ticket, why, record)
    return run_here(q, ticket, why, test_args) if claimed else None
