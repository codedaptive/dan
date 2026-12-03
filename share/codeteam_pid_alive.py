"""Whether a process id names a live process: the kill-0 probe, then the kernel's state and start time for it.

The state and start time come from sysctl(KERN_PROC_PID) through ctypes, not from ps: watch_build calls pid_alive
over a process tree every 0.1 s, and a ps fork costs about 123 ms under load.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import functools
import os
import struct

# sysctl name for one process's struct kinfo_proc: CTL_KERN, KERN_PROC, KERN_PROC_PID.
_MIB = (1, 14, 1)
# Layout of struct kinfo_proc on macOS arm64: its size, kp_proc.p_un.p_starttime (a timeval at offset 0, read as
# tv_sec int64 and tv_usec int32), and kp_proc.p_stat (one byte at offset 36).
_KINFO_PROC_SIZE = 648
_STARTTIME = "qi"
_P_STAT_OFFSET = 36
_SZOMB = 5


def pid_alive(pid, *, started: float | None = None) -> bool:
    """True when `pid` is a positive int whose process exists and has not exited, even under another user.

    pid <= 0 is False: os.kill with 0 or a negative pid signals a process group (-1: every process it may signal),
    so kill-0 would answer for many processes. A zombie (exited, not yet reaped) is False. `started` is the
    caller's job start time in epoch seconds: a process that started after it holds a reused pid, so False. The
    comparison is in whole seconds (the process's start truncated, against int(started)), so a process started in
    the same second as the job counts as the job's. When the kernel read fails, the kill-0 answer stands.
    """
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    proc = _read_proc(pid)
    if proc is None:
        return True
    state, start = proc
    if state == _SZOMB:
        return False
    return started is None or start <= int(started)


@functools.cache
def _sysctl():
    """libc's sysctl with its argument types set, loaded once (pid_alive runs every 0.1 s)."""
    sysctl = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True).sysctl
    sysctl.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_uint, ctypes.c_void_p,
                       ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p, ctypes.c_size_t]
    return sysctl


def _read_proc(pid: int) -> tuple[int, int] | None:
    """(p_stat, start in whole epoch seconds) for `pid`, or None when the read fails in any way."""
    try:
        mib = (ctypes.c_int * 4)(*_MIB, pid)
        buf = ctypes.create_string_buffer(_KINFO_PROC_SIZE)
        size = ctypes.c_size_t(_KINFO_PROC_SIZE)
        if _sysctl()(mib, 4, buf, ctypes.byref(size), None, 0) != 0 or size.value != _KINFO_PROC_SIZE:
            return None
        return buf.raw[_P_STAT_OFFSET], struct.unpack_from(_STARTTIME, buf.raw, 0)[0]
    # The contract's fallback covers every failure of the read: no libc, a missing symbol, a ctypes error.
    except Exception:
        return None
