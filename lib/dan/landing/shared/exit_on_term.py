import signal
import sys
from types import FrameType
from typing import NoReturn


class Terminated(BaseException):
    def __init__(self, signum: int) -> None:
        super().__init__(signum)
        self.signum = signum


def stop_sweep(signum: int, frame: FrameType | None) -> NoReturn:
    """Unwind the sweep past steps that catch SystemExit."""
    raise Terminated(signum)


def exit_on_term(signum: int, frame: FrameType | None) -> NoReturn:
    """Turn SIGTERM or SIGHUP into SystemExit for commands that let it propagate."""
    print(f"land: stopped ({signal.Signals(signum).name}); restoring the trees and records", file=sys.stderr, flush=True)
    sys.exit(128 + signum)
