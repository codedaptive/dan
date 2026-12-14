import sys

from dan.paths.queue import queue_path
from dan.buildq.runner.runner import Runner
from dan.buildq.runner.serve import serve
from dan.buildq.runner.take_runner_lock import take_runner_lock
from dan.model.errors import LockStall


def main(ports, argv: list[str]) -> int:
    once, standby = "--once" in argv, "--standby" in argv
    q = ports.cwd / queue_path(ports.env, ports.expand, lambda: ports.root)
    conf = ports.cwd / ports.expand(ports.env.get("CODETEAM_QUEUE_CONF") or q.parent / "queue.toml")
    # A queued or running run job's file holds the submitter's whole environment, so no one else may read the folder.
    # Settled records' env is emptied here, once the lock is taken, and again whenever a job settles (D560). On a stuck
    # Q/.lock the clean stops at the write that gave up (records it already cleaned stay cleaned) and the runner serves
    # on, below.
    ports.files.ensure_folder(q, private=True)
    lock = take_runner_lock(ports, q, standby)
    if lock is None:
        return 0
    runner = Runner(ports, q, conf)
    try:
        ports.rules.clean_settled_env(runner.queue)
    except LockStall as e:
        # The runner serves anyway: a stuck Q/.lock must not keep every queued job from starting.
        print(f"buildq: {e}; settled records keep their env until the runner next starts", file=sys.stderr, flush=True)
    return serve(runner, q, lock, once)
