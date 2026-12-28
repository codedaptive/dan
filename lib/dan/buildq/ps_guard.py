from __future__ import annotations

from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.paths.queue import queue_path
from dan.ports.files import Files
from dan.ports.proc import Proc

if TYPE_CHECKING:
    from dan.buildq.dependencies import Ports


class PsGuard:
    def __init__(self, proc: Proc, files: Files, path: Path) -> None:
        self.proc = proc
        self.files = files
        self.path = path

    @classmethod
    def for_watchdog(cls, ports: Ports) -> PsGuard:
        return cls(ports.proc, ports.files,
                   queue_path(ports.env, ports.expand, lambda: ports.root) / "ps-survivor-watchdog.pid")

    def run(self, argv: Sequence[str], **kw) -> Result:
        try:
            record = self.files.read_text(self.path).strip()
            pid = int(record) if record.isdecimal() else 0
        except (OSError, ValueError):
            pid = 0
        if pid > 0:
            if self.proc.pid_alive(pid):
                raise ProcessError(f"previous ps child {pid} is still alive")
            with suppress(OSError):
                self.files.remove(self.path, missing_ok=True)
        try:
            return self.proc.run(argv, **kw)
        except ProcessError as error:
            if error.pid is not None:
                with suppress(OSError):
                    self.files.write_atomic(self.path, str(error.pid))
            raise
