import ctypes
import functools

from dan.adapters.proc_os.process_entry import ProcessEntry
from dan.adapters.proc_os.unicode_string import UnicodeString

_SNAP_PROCESS = 0x2
_INVALID_HANDLE = ctypes.c_void_p(-1).value
_BASIC_INFORMATION = 0
_COMMAND_LINE_INFORMATION = 60
_BUFFER_TOO_SMALL = (0xC0000004, 0x80000005, 0xC0000023)


class Kernel32:
    """The Windows process calls, one method each. An OS failure answers None, False or []."""

    def __init__(self):
        self._error = 0

    def open_process(self, pid: int, access: int) -> int | None:
        handle = _libraries()[0].OpenProcess(access, False, pid)
        if handle is None:
            self._record_error()
        return handle

    def last_error(self) -> int:
        return self._error

    def exit_code(self, handle: int) -> int | None:
        code = ctypes.c_uint32()
        if _libraries()[0].GetExitCodeProcess(handle, ctypes.byref(code)):
            return code.value
        self._record_error()
        return None

    def creation_time(self, handle: int) -> int | None:
        times = [(ctypes.c_uint32 * 2)() for _ in range(4)]
        if _libraries()[0].GetProcessTimes(handle, *map(ctypes.byref, times)):
            low, high = times[0]
            return high << 32 | low
        self._record_error()
        return None

    def terminate(self, handle: int, code: int) -> bool:
        if _libraries()[0].TerminateProcess(handle, code):
            return True
        self._record_error()
        return False

    def generate_console_ctrl_event(self, event: int, group: int) -> bool:
        if _libraries()[0].GenerateConsoleCtrlEvent(event, group):
            return True
        self._record_error()
        return False

    def close(self, handle: int) -> None:
        if not _libraries()[0].CloseHandle(handle):
            self._record_error()

    def snapshot(self) -> list[tuple[int, int]]:
        return self.strict_snapshot() or []

    def strict_snapshot(self) -> list[tuple[int, int]] | None:
        kernel32 = _libraries()[0]
        handle = kernel32.CreateToolhelp32Snapshot(_SNAP_PROCESS, 0)
        if handle == _INVALID_HANDLE:
            self._record_error()
            return None
        entry = ProcessEntry(dwSize=ctypes.sizeof(ProcessEntry))
        found = []
        try:
            more = kernel32.Process32FirstW(handle, ctypes.byref(entry))
            while more:
                found.append((entry.th32ProcessID, entry.th32ParentProcessID))
                more = kernel32.Process32NextW(handle, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(handle)
        return found

    def command_line(self, handle: int) -> str | None:
        buffer = ctypes.create_string_buffer(ctypes.sizeof(UnicodeString))
        needed = ctypes.c_uint32()
        status = _query(handle, _COMMAND_LINE_INFORMATION, buffer, needed)
        if status & 0xFFFFFFFF in _BUFFER_TOO_SMALL:
            buffer = ctypes.create_string_buffer(needed.value)
            status = _query(handle, _COMMAND_LINE_INFORMATION, buffer, needed)
        if status < 0:
            return None
        text = UnicodeString.from_buffer(buffer)
        if text.Buffer is None:
            return None
        return ctypes.wstring_at(text.Buffer, text.Length // 2)

    def current_directory(self, handle: int) -> str | None:
        basic = (ctypes.c_void_p * 6)()
        if _query(handle, _BASIC_INFORMATION, basic, ctypes.c_uint32()) < 0:
            return None
        peb = basic[1] or 0
        pointer = self._read(handle, peb + 0x20, ctypes.sizeof(ctypes.c_void_p))
        if pointer is None:
            return None
        parameters = int.from_bytes(pointer, "little")
        header = self._read(handle, parameters + 0x38, ctypes.sizeof(UnicodeString))
        if header is None:
            return None
        text = UnicodeString.from_buffer_copy(header)
        data = self._read(handle, text.Buffer, text.Length)
        if data is None:
            return None
        path = data.decode("utf-16-le", "surrogatepass")
        drive_root = len(path) == 3 and path[1] == ":"
        return path if drive_root else path.removesuffix("\\")

    def _read(self, handle, address, size):
        buffer = ctypes.create_string_buffer(size)
        done = ctypes.c_size_t()
        if _libraries()[0].ReadProcessMemory(handle, address, buffer, size, ctypes.byref(done)):
            return buffer.raw
        self._record_error()
        return None

    def _record_error(self):
        self._error = ctypes.get_last_error()


def _query(handle, information, buffer, needed):
    return _libraries()[1].NtQueryInformationProcess(
        handle, information, buffer, ctypes.sizeof(buffer), ctypes.byref(needed))


@functools.cache
def _libraries():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll", use_last_error=True)
    handle = pointer = ctypes.c_void_p
    dword, boolean, size = ctypes.c_uint32, ctypes.c_int, ctypes.c_size_t
    for library, name, result, arguments in (
        (kernel32, "OpenProcess", handle, (dword, boolean, dword)),
        (kernel32, "GetExitCodeProcess", boolean, (handle, pointer)),
        (kernel32, "GetProcessTimes", boolean, (handle, pointer, pointer, pointer, pointer)),
        (kernel32, "TerminateProcess", boolean, (handle, dword)),
        (kernel32, "CloseHandle", boolean, (handle,)),
        (kernel32, "GenerateConsoleCtrlEvent", boolean, (dword, dword)),
        (kernel32, "CreateToolhelp32Snapshot", handle, (dword, dword)),
        (kernel32, "Process32FirstW", boolean, (handle, pointer)),
        (kernel32, "Process32NextW", boolean, (handle, pointer)),
        (kernel32, "ReadProcessMemory", boolean, (handle, pointer, pointer, size, pointer)),
        (ntdll, "NtQueryInformationProcess", ctypes.c_long, (handle, ctypes.c_int, pointer, dword, pointer)),
    ):
        function = getattr(library, name)
        function.restype, function.argtypes = result, arguments
    return kernel32, ntdll
