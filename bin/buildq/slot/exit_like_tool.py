from __future__ import annotations

import contextlib
import os
import signal
import sys
from typing import NoReturn


def exit_like_tool(code: int) -> NoReturn:
    """Ends this process the way the tool ended: with its exit code, or, for a tool killed by signal N (code -N), by
    signal N too, as an exec'd tool would have died, and with 128+N only if that signal does not end it."""
    if code >= 0:
        sys.exit(code)
    with contextlib.suppress(OSError):  # SIGKILL takes no handler, so there is none to reset
        signal.signal(-code, signal.SIG_DFL)
    os.kill(os.getpid(), -code)
    sys.exit(128 - code)
