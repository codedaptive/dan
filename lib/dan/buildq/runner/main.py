from dan.buildq.runner.logged_exit import logged_exit
from dan.buildq.runner.runner import Runner
from dan.buildq.runner.runner_log import runner_log
from dan.buildq.runner.say import say
from dan.buildq.runner.serve_loop import serve_loop
from dan.buildq.runner.startup_queue import StartupQueue
from dan.buildq.runner.take_runner_lock import take_runner_lock
from dan.model.errors import LockStall
from dan.paths.queue import queue_path
from dan.paths.queue_conf_path import queue_conf_path


def main(ports, argv: list[str]) -> int:
    once, standby = "--once" in argv, "--standby" in argv
    q = ports.cwd / queue_path(ports.env, ports.expand, lambda: ports.root)

    def _body() -> str:
        conf = queue_conf_path(ports.env, ports.cwd, q.parent / "queue.toml", ports.expand)
        ports.files.ensure_folder(q, private=True)
        lock = take_runner_lock(ports, q, standby)
        if lock is None:
            return "runner lock held by another runner"
        runner_log(ports, q, f"start argv={argv}")
        runner = Runner(ports, q, conf)
        try:
            ports.rules.clean_settled_env(StartupQueue(runner))
        except LockStall as e:
            say(f"buildq: {e}; settled records keep their env until the runner next starts")
        return serve_loop(runner, q, lock, once)

    return logged_exit(ports, q, _body)
