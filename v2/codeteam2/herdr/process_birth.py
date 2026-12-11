"""process_birth: a process's start time, read from the macOS kernel, as its birth token."""
import ctypes

# libproc's proc_pidinfo reads the kernel's record in-process: no fork per read (as `ps -o lstart` needs),
# microsecond resolution (lstart shows whole seconds), and only the standard library.
_LIBPROC = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
_PROC_PIDTBSDINFO = 3
# sizeof(struct proc_bsdinfo); pbi_start_tvsec and pbi_start_tvusec are its uint64s at offsets 120 and 128.
_BSDINFO_SIZE = 136
_START_SEC = 120
_START_USEC = 128


def process_birth(pid: int) -> str | None:
    """pid's start time as "sec.usec", or None when pid is not a positive int or the kernel fills no record
    (ESRCH: the process is gone; EPERM: it is not ours to read)."""
    if not isinstance(pid, int) or pid <= 0:
        return None
    buf = ctypes.create_string_buffer(_BSDINFO_SIZE)
    if _LIBPROC.proc_pidinfo(pid, _PROC_PIDTBSDINFO, 0, buf, _BSDINFO_SIZE) != _BSDINFO_SIZE:
        return None
    sec = ctypes.c_uint64.from_buffer(buf, _START_SEC).value
    usec = ctypes.c_uint64.from_buffer(buf, _START_USEC).value
    return f"{sec}.{usec:06d}"
