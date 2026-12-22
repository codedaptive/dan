import signal
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def held_signals(signums: tuple[int, ...]) -> Iterator[None]:
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, signums)
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)
