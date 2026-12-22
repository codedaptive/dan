import signal
import sys
from types import FrameType
from typing import NoReturn


def exit_on_term(signum: int, frame: FrameType | None) -> NoReturn:
    """SIGTERM or SIGHUP as SystemExit, so the finally blocks of a stopped land still run."""
    print(f"land: stopped ({signal.Signals(signum).name}); restoring the trees and records", file=sys.stderr, flush=True)
    sys.exit(128 + signum)
