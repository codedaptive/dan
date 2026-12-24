from collections.abc import Callable
from pathlib import Path

from dan.buildq.dependencies import Ports
from dan.buildq.runner.exit_on_signals import exit_on_signals
from dan.buildq.runner.exit_signals import EXIT_SIGNALS
from dan.buildq.runner.held_signals import held_signals
from dan.buildq.runner.runner_log import runner_log
from dan.buildq.runner.signal_exit import signal_exit
from dan.buildq.runner.signal_latch import SignalLatch


def logged_exit(ports: Ports, q: Path, body: Callable[[], str]) -> int:
    latch = SignalLatch()
    try:
        try:
            exit_on_signals(latch)
            reason = body()
            with held_signals(EXIT_SIGNALS):
                latch.settle()
                runner_log(ports, q, f"exit 0: {reason}")
        except Exception as e:
            with held_signals(EXIT_SIGNALS):
                latch.settle()
                runner_log(ports, q, f"exit: {type(e).__name__}: {e}")
            raise
    except KeyboardInterrupt as e:
        return signal_exit(ports, q, e)
    return 0
