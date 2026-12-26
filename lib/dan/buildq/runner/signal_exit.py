import signal
from pathlib import Path

from dan.buildq.dependencies import Ports
from dan.buildq.runner.runner_log import runner_log


def signal_exit(ports: Ports, q: Path, error: KeyboardInterrupt) -> int:
    sig = signal.Signals(getattr(error, "signum", signal.SIGTERM))
    ppid = ports.proc.ppid(ports.pid)
    runner_log(ports, q, f"exit: signal {sig.value} {sig.name}, sender unknown, ppid={'none' if ppid is None else ppid}")
    return 128 + sig
