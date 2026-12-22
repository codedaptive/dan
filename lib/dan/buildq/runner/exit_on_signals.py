import signal

from dan.buildq.runner.held_signals import held_signals
from dan.buildq.runner.signal_latch import SignalLatch


EXIT_SIGNALS = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)


def exit_on_signals(latch: SignalLatch) -> None:
    with held_signals(EXIT_SIGNALS):
        for signum in EXIT_SIGNALS:
            signal.signal(signum, latch)
