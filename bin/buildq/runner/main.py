import os
from pathlib import Path
import sys

import codeteam_clean_settled_env

from buildq.queue_dir import queue_dir
from buildq.runner.lock_stall import LockStall
from buildq.runner.runner import Runner
from buildq.runner.serve import serve
from buildq.runner.take_runner_lock import take_runner_lock


def main(argv: list[str]) -> int:
    once, standby = "--once" in argv, "--standby" in argv
    q = queue_dir().absolute()
    conf = Path(os.path.expanduser(os.environ.get("CODETEAM_QUEUE_CONF") or q.parent / "queue.toml")).absolute()
    # A queued or running run job's file holds the submitter's whole environment, so no one else may read the folder.
    # Settled records' env is emptied here, once the lock is taken, and again whenever a job settles (D560). On a stuck
    # Q/.lock the clean stops at the write that gave up (records it already cleaned stay cleaned) and the runner serves
    # on, below.
    q.mkdir(mode=0o700, parents=True, exist_ok=True)
    q.chmod(0o700)
    lock = take_runner_lock(q, standby)
    if lock is None:
        return 0
    os.chdir("/")
    runner = Runner(q, conf)
    try:
        codeteam_clean_settled_env.clean_settled_env(runner.queue)
    except LockStall as e:
        # The runner serves anyway: a stuck Q/.lock must not keep every queued job from starting.
        print(f"buildq: {e}; settled records keep their env until the runner next starts", file=sys.stderr, flush=True)
    return serve(runner, q, lock, once)
