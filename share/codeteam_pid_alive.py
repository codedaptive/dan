"""Whether a process id names a live process, by the kill-0 probe."""

import os


def pid_alive(pid) -> bool:
    """True when `pid` is a positive int whose process exists, even under another user.

    pid <= 0 is False: os.kill with 0 or a negative pid signals a process group (-1: every process it may signal),
    so kill-0 would answer for many processes.
    """
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True
