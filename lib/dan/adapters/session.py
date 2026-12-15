"""Native process responsibility for the macOS session command."""

import ctypes
import ctypes.util
import os
import signal
import sys


def spawn_owned(cmd, exit_status):
    try:
        libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
        disclaim = libc.responsibility_spawnattrs_setdisclaim
    except (OSError, AttributeError, TypeError):
        try:
            os.execv(cmd[0], cmd)
        except OSError as err:
            sys.stderr.write(f"codeteam-own: {cmd[0]}: {err.strerror}\n")
            return 127
    attr = ctypes.c_void_p()
    libc.posix_spawnattr_init(ctypes.byref(attr))
    disclaim(ctypes.byref(attr), 1)
    args = (ctypes.c_char_p * (len(cmd) + 1))(*[a.encode() for a in cmd], None)
    env = (ctypes.c_char_p * (len(os.environ) + 1))(*[f"{k}={v}".encode() for k, v in os.environ.items()], None)
    pid, early = ctypes.c_int(), []

    def forward(n, _frame):
        if not pid.value:
            early.append(n)
            return
        try:
            os.kill(pid.value, n)
        except ProcessLookupError:  # the command has already gone; waitpid reports how
            pass

    # The handlers go in before the spawn (Orc-Codeteam-jj #4561): a TERM between posix_spawn and the handlers
    # killed the wrapper and left the command running. Python runs a handler between bytecodes, never inside the
    # posix_spawn call, so one sees either no pid yet (kept in early, sent on below) or the command's pid.
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, forward)
    err = libc.posix_spawn(ctypes.byref(pid), cmd[0].encode(), None, ctypes.byref(attr), args, env)
    if err:
        sys.stderr.write(f"codeteam-own: {cmd[0]}: {os.strerror(err)}\n")
        return 127
    for n in early:
        forward(n, None)
    return exit_status(pid.value)
