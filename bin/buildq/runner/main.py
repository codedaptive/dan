import os
from pathlib import Path

import codeteam_clean_settled_env

from buildq import repo_root
from buildq.runner.runner import Runner
from buildq.runner.serve import serve
from buildq.runner.take_runner_lock import take_runner_lock


def main(argv: list[str]) -> int:
    once, standby = "--once" in argv, "--standby" in argv
    q = Path(os.environ.get("CODETEAM_QUEUE_DIR") or repo_root.ROOT / "run" / "queue").absolute()
    conf = Path(os.environ.get("CODETEAM_QUEUE_CONF") or q.parent / "queue.toml").absolute()
    # A queued or running run job's file holds the submitter's whole environment, so no one else may read the folder.
    # Settled records' env is emptied here, once the lock is taken, and again whenever a job settles (D560).
    q.mkdir(mode=0o700, parents=True, exist_ok=True)
    q.chmod(0o700)
    lock = take_runner_lock(q, standby)
    if lock is None:
        return 0
    os.chdir("/")
    runner = Runner(q, conf)
    codeteam_clean_settled_env.clean_settled_env(runner.queue)
    return serve(runner, q, lock, once)
