from dan.adapters.proc_os.kernel32_constants import ERROR_ACCESS_DENIED, ERROR_INVALID_PARAMETER, STILL_ACTIVE


class FakeKernel32:
    def __init__(self, table: dict[int, dict]):
        self.table = table
        self.error = 0
        self.handles = set()
        self.terminated = []
        self.ctrl_events = []
        self.snapshot_fails = False

    def open_process(self, pid: int, access: int) -> object | None:
        row = self.table.get(pid)
        if row is None or row.get("gone"):
            self.error = ERROR_INVALID_PARAMETER
            return None
        if row.get("denied") or access & ~row.get("rights", 0xFFFFFFFF):
            self.error = ERROR_ACCESS_DENIED
            return None
        handle = object()
        self.handles.add((handle, pid))
        return handle

    def last_error(self) -> int:
        return self.error

    def _row(self, handle):
        return self.table[next(pid for item, pid in self.handles if item is handle)]

    def exit_code(self, handle) -> int | None:
        if not any(item is handle for item, _ in self.handles):
            return None
        return self._row(handle).get("exit", STILL_ACTIVE)

    def creation_time(self, handle) -> int | None:
        return self._row(handle)["time"]

    def terminate(self, handle, code: int) -> bool:
        pid = next(pid for item, pid in self.handles if item is handle)
        row = self.table[pid]
        if row.get("terminate_fails"):
            return False
        self.terminated.append((pid, code))
        row["exit"] = code
        return True

    def generate_console_ctrl_event(self, event: int, group: int) -> bool:
        row = self.table.get(group)
        if row is None or row.get("gone"):
            self.error = ERROR_INVALID_PARAMETER
            return False
        self.ctrl_events.append((event, group))
        return True

    def close(self, handle) -> None:
        self.handles.remove(next(item for item in self.handles if item[0] is handle))

    def snapshot(self) -> list[tuple[int, int]]:
        return self.strict_snapshot() or []

    def strict_snapshot(self) -> list[tuple[int, int]] | None:
        if self.snapshot_fails:
            return None
        return [(pid, row["parent"]) for pid, row in self.table.items() if not row.get("gone")]

    def command_line(self, handle) -> str | None:
        return self._row(handle)["command"]

    def current_directory(self, handle) -> str | None:
        return self._row(handle)["cwd"]
