"""Run a job here when the runner cannot, once no live job it sees holds its worktree and port (SPEC.md)."""

from dan.zone.claim_fallback import claim_fallback
from dan.zone.pause_until import pause_until
from dan.zone.print_waiting import print_waiting
from dan.zone.read_job import read_job
from dan.zone.run_here import run_here

TREE_BUSY = ("WAITING: the runner is not responding and a job is running in this worktree; "
             "waiting for it before running here")
STAYS_QUEUED = ("QUEUED: the runner is not responding and a job is running in this worktree; "
                "the job stays queued for the runner")


def run_fallback(q, ticket, why, record, test_args, max_s, deadline, *, ports):
    """Claim the job (claim_fallback) and run it without the runner (run_here: under codeteam-slot, in a detached
    child this process waits for), returning the test's exit code, 7 when it got no build slot or 2 when it could not
    start; with no ticket (the queue failed) it runs at once, in a slotted child whose output this process passes on.
    While a live job it sees holds the worktree, print TREE_BUSY once and try again every CCDAN_BUILDQ_TICK, the
    last sleep cut at the deadline (epoch seconds; None: no limit), then print where the job stands and return 4. The
    deadline bounds the wait only: a claimed job runs to completion.
    None, the job left to the runner: the runner started it first, or max_s is None (no --wait given) and the tree
    is busy, which prints STAYS_QUEUED once since nothing waits."""
    claimed = ticket is None or claim_fallback(q, ticket, why, record, ports=ports)
    if claimed is None:
        print(TREE_BUSY if max_s is not None else STAYS_QUEUED, flush=True)
    while claimed is None:
        if max_s is None:
            return None
        if deadline and ports.clock.now() >= deadline:
            print_waiting(q, read_job(q, ticket, ports=ports), ports=ports)
            return 4
        pause_until(deadline, ports=ports)
        claimed = claim_fallback(q, ticket, why, record, ports=ports)
    return run_here(q, ticket, why, test_args, ports=ports) if claimed else None
