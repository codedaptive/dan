from dan.paths.queue import queue_path
from dan.buildq.runner.runner import Runner
from dan.buildq.runner.runner_log import runner_log
from dan.buildq.runner.say import say
from dan.buildq.runner.serve import serve
from dan.buildq.runner.take_runner_lock import take_runner_lock
from dan.model.errors import LockStall


def main(ports, argv: list[str]) -> int:
    once, standby = "--once" in argv, "--standby" in argv
    q = ports.cwd / queue_path(ports.env, ports.expand, lambda: ports.root)
    conf = ports.cwd / ports.expand(ports.env.get("CODETEAM_QUEUE_CONF") or q.parent / "queue.toml")
    ports.files.ensure_folder(q, private=True)
    lock = take_runner_lock(ports, q, standby)
    if lock is None:
        return 0
    runner_log(ports, q, f"start argv={argv}")
    runner = Runner(ports, q, conf)
    try:
        ports.rules.clean_settled_env(runner.queue)
    except LockStall as e:
        say(f"buildq: {e}; settled records keep their env until the runner next starts")
    return serve(runner, q, lock, once)
