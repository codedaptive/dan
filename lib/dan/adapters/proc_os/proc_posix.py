"""Process table, command line and folder reads through ps, procfs and lsof, and kinfo_proc through sysctl."""
import functools
import os
import struct
import sys

from dan.model.errors import ProcessError

_MIB = (1, 14, 1)
_KINFO_PROC_SIZE = 648
_STARTTIME = "qi"
_P_STAT_OFFSET = 36
_SZOMB = 5


class PosixQueries:
    def __init__(self, run):
        self._run = run

    def table(self):
        listing = self._listing("-A", "-o", "pid=,ppid=")
        try:
            return [(int(child), int(parent)) for child, parent in map(str.split, listing.splitlines())]
        except ValueError as e:
            raise ProcessError("invalid process table") from e

    def command(self, pid):
        ps = self._quiet(["ps", "-ww", "-o", "command=", "-p", str(pid)])
        return None if ps is None or ps.returncode else ps.text().strip() or None

    def cwd(self, pid):
        if sys.platform == "linux":
            try:
                return os.readlink(f"/proc/{pid}/cwd")
            except OSError:
                return None
        lsof = self._quiet(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"])
        if lsof is None or lsof.returncode:
            return None
        return next((line[1:] for line in lsof.text().splitlines() if line.startswith("n")), None)

    def find(self, text):
        rows = (line.strip().partition(" ") for line in self._listing("-ww", "-A", "-o", "pid=,command=").splitlines())
        return [int(pid) for pid, _, command in rows if text in command and int(pid) != os.getpid()]

    def _quiet(self, argv):
        try:
            return self._run(argv)
        except ProcessError:
            return None

    def _listing(self, *options):
        ps = self._run(["ps", *options])
        if ps.returncode:
            raise ProcessError(ps.stderr.decode(errors="replace"))
        return ps.text()


@functools.cache
def _sysctl():
    """libc's sysctl with its argument types set, loaded once (pid_alive runs every 0.1 s)."""
    import ctypes.util
    sysctl = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True).sysctl
    sysctl.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_uint, ctypes.c_void_p,
                       ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p, ctypes.c_size_t]
    return sysctl


def _read_proc(pid: int) -> tuple[int, int, int] | None:
    """(p_stat, start in epoch seconds, microseconds) for `pid`, or None when the read fails in any way."""
    try:
        import ctypes
        mib = (ctypes.c_int * 4)(*_MIB, pid)
        buf = ctypes.create_string_buffer(_KINFO_PROC_SIZE)
        size = ctypes.c_size_t(_KINFO_PROC_SIZE)
        if _sysctl()(mib, 4, buf, ctypes.byref(size), None, 0) != 0 or size.value != _KINFO_PROC_SIZE:
            return None
        return buf.raw[_P_STAT_OFFSET], *struct.unpack_from(_STARTTIME, buf.raw, 0)
    except Exception:
        return None
