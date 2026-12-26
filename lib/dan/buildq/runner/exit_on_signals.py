import signal

from dan.buildq.runner.exit_signals import EXIT_SIGNALS
from dan.buildq.runner.signal_latch import SignalLatch
from dan.ports.proc import Proc


def exit_on_signals(proc: Proc, latch: SignalLatch) -> None:
    with proc.held_signals(EXIT_SIGNALS):
        for signum in EXIT_SIGNALS:
            signal.signal(signum, latch)
