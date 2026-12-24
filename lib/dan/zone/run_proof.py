import signal
from collections.abc import Callable
from pathlib import Path

from dan.jin.argv import proof_level
from dan.model.errors import JinError, ProcessError
from dan.paths.env_name import env_name
from dan.timefmt.env_seconds import env_seconds
from dan.zone.ccjin_exit import NO_VERDICT
from dan.zone.ports import Ports
from dan.zone.run_stop_tree import stop_tree


def run_proof(root: Path, stopped: Callable[[], bool], *, ports: Ports) -> int:
    level = proof_level(root, ports.env)
    print(f"ccjin prove --level {level}", flush=True)
    log = ports.queue / f"{ports.env[env_name('CODETEAM_BUILDQ_TICKET')]}.log"
    tick = env_seconds(env_name("CODETEAM_BUILDQ_TICK"), 1, env=ports.env)
    for _ in range(2):
        try:
            pid = ports.jin.start_prove(root, level=level, env=ports.env, log=str(log), nice=None)
        except (ProcessError, JinError) as error:
            print(f"ccjin prove cannot run: {error}")
            return NO_VERDICT
        try:
            while (rc := ports.proc.wait(pid, timeout=tick)) is None:
                if stopped():
                    return stop_tree(pid, 10, ports=ports)
        except KeyboardInterrupt:
            ports.proc.kill_tree(pid, signal.SIGTERM)
            raise
        if rc in (0, 1):
            return rc
        if rc != 5 or stopped():
            break
    return NO_VERDICT
