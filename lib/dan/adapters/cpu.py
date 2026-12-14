"""Own and reaped-child CPU seconds from macOS libproc."""
from __future__ import annotations

import ctypes
from functools import lru_cache


class _RusageInfoV2(ctypes.Structure):
    # Keep the full V2 layout: libproc writes the entire structure, including disk I/O fields.
    _fields_ = [("ri_uuid", ctypes.c_uint8 * 16)] + [
        (name, ctypes.c_uint64) for name in (
            "ri_user_time", "ri_system_time", "ri_pkg_idle_wkups", "ri_interrupt_wkups",
            "ri_pageins", "ri_wired_size", "ri_resident_size", "ri_phys_footprint",
            "ri_proc_start_abstime", "ri_proc_exit_abstime", "ri_child_user_time",
            "ri_child_system_time", "ri_child_pkg_idle_wkups", "ri_child_interrupt_wkups",
            "ri_child_pageins", "ri_child_elapsed_abstime", "ri_diskio_bytesread",
            "ri_diskio_byteswritten",
        )
    ]


class _MachTimebase(ctypes.Structure):
    _fields_ = [("numer", ctypes.c_uint32), ("denom", ctypes.c_uint32)]


@lru_cache(maxsize=1)
def _rusage_api():
    libproc = ctypes.CDLL("/usr/lib/libproc.dylib")
    libproc.proc_pid_rusage.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    libproc.proc_pid_rusage.restype = ctypes.c_int
    system = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    system.mach_timebase_info.argtypes = [ctypes.POINTER(_MachTimebase)]
    system.mach_timebase_info.restype = ctypes.c_int
    timebase = _MachTimebase()
    if system.mach_timebase_info(ctypes.byref(timebase)) != 0 or not timebase.denom:
        raise OSError("mach timebase unavailable")
    return libproc, timebase.numer / timebase.denom / 1e9


def rusage_cpu(pid: int) -> float | None:
    """Own and reaped-children CPU seconds, or unknown if the native reader fails."""
    try:
        libproc, seconds_per_tick = _rusage_api()
        info = _RusageInfoV2()
        # RUSAGE_INFO_V2 includes reaped children, so workers between ps samples still count.
        if libproc.proc_pid_rusage(pid, 2, ctypes.byref(info)) != 0:
            return None
        return (info.ri_user_time + info.ri_system_time + info.ri_child_user_time
                + info.ri_child_system_time) * seconds_per_tick
    except Exception:
        # Sampling failure must never turn unknown progress into permission to kill.
        return None
