from __future__ import annotations

import json
from contextlib import suppress
from math import isfinite
from pathlib import Path

from dan.model.errors import FileError


class PsSurvivor:
    def __init__(self, proc, files, clock, path: Path) -> None:
        self.proc = proc
        self.files = files
        self.clock = clock
        self.path = path

    def live_pid(self) -> int | None:
        try:
            record = json.loads(self.files.read_text(self.path))
        except FileError:
            return None
        except (ValueError, RecursionError):
            record = None
        if isinstance(record, dict):
            pid, started = record.get("pid"), record.get("started")
            if (type(pid) is int and type(started) is float and isfinite(started)
                    and self.proc.pid_alive(pid, started=started)):
                return pid
        with suppress(FileError):
            self.files.remove(self.path, missing_ok=True)
        return None

    def save(self, pid: int) -> None:
        with suppress(FileError):
            self.files.ensure_folder(self.path.parent)
            self.files.write_atomic(self.path, json.dumps({"pid": pid, "started": self.clock.now()}))
