"""Process reads and terminations over the Kernel32 seam."""
import errno
import os
from contextlib import contextmanager

from dan.adapters.proc_os.kernel32_constants import (CTRL_BREAK_EVENT, ERROR_ACCESS_DENIED, ERROR_INVALID_PARAMETER,
                                             PROCESS_QUERY_INFORMATION, PROCESS_QUERY_LIMITED_INFORMATION,
                                             PROCESS_TERMINATE, PROCESS_VM_READ, STILL_ACTIVE)

_UNIX_EPOCH_FILETIME = 116444736000000000
_MAX_PID = 0xFFFFFFFF
_ERRNOS = {ERROR_ACCESS_DENIED: errno.EACCES, ERROR_INVALID_PARAMETER: errno.ESRCH}


class WindowsProcesses:
    def __init__(self, system):
        self._system = system

    def pid_alive(self, pid, started):
        with self._opened(pid) as handle:
            if handle is None:
                return pid <= _MAX_PID and self._system.last_error() == ERROR_ACCESS_DENIED
            if self._system.exit_code(handle) != STILL_ACTIVE:
                return False
            created = None if started is None else self._system.creation_time(handle)
            return created is None or _epoch_micros(created) // 1_000_000 <= int(started)

    def birth(self, pid):
        created = self._running(pid, self._system.creation_time)
        if created is None:
            return None
        seconds, micros = divmod(_epoch_micros(created), 1_000_000)
        return f"{seconds}.{micros:06d}"

    def terminate(self, pid, code):
        if code == 0:
            if self.pid_alive(pid, None):
                return
            raise OSError(errno.ESRCH, f"no process {pid}")
        with self._opened(pid, PROCESS_TERMINATE) as handle:
            if handle is not None and self._system.terminate(handle, code):
                return
            error = self._system.last_error()
        raise OSError(_ERRNOS.get(error, errno.EIO), f"cannot terminate pid {pid}: Windows error {error}")

    def interrupt(self, pid):
        if not self._system.generate_console_ctrl_event(CTRL_BREAK_EVENT, pid):
            error = self._system.last_error()
            raise OSError(_ERRNOS.get(error, errno.EIO), f"cannot interrupt pid {pid}: Windows error {error}")

    def table(self):
        rows = self._system.snapshot()
        created = {pid: self._created(pid) for pid, _ in rows}
        return [(pid, parent) for pid, parent in rows
                if created[pid] is None or created.get(parent) is None or created[pid] >= created[parent]]

    def command(self, pid):
        return self._running(pid, self._system.command_line)

    def cwd(self, pid):
        return self._running(pid, self._system.current_directory,
                             PROCESS_QUERY_INFORMATION | PROCESS_VM_READ)

    def find(self, text):
        return [pid for pid, _ in self._system.snapshot()
                if pid != os.getpid() and (command := self.command(pid)) is not None and text in command]

    @contextmanager
    def _opened(self, pid, access=PROCESS_QUERY_LIMITED_INFORMATION):
        handle = self._system.open_process(pid, access) if pid <= _MAX_PID else None
        try:
            yield handle
        finally:
            if handle is not None:
                self._system.close(handle)

    def _running(self, pid, read, access=PROCESS_QUERY_LIMITED_INFORMATION):
        with self._opened(pid, access) as handle:
            if handle is None or self._system.exit_code(handle) != STILL_ACTIVE:
                return None
            return read(handle)

    def _created(self, pid):
        with self._opened(pid) as handle:
            return None if handle is None else self._system.creation_time(handle)


def _epoch_micros(filetime):
    return (filetime - _UNIX_EPOCH_FILETIME) // 10
