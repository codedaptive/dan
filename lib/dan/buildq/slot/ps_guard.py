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

    def _check_survivor(self) -> None:
        try:
            raw_pid, epoch = self.files.read_text(self.path).split()
            if not raw_pid.isdecimal() or (epoch != "-" and not epoch.isdecimal()):
                raise ValueError
            pid = int(raw_pid)
            started = self.files.info(self.path).mtime_ns // 1_000_000_000 if epoch == "-" else int(epoch)
        except OSError:
            return
        except ValueError:
            pass
        else:
            if self.proc.pid_alive(pid, started=started):
                raise ProcessError(f"previous ps child {pid} is still alive")
        with suppress(OSError):
            self.files.remove(self.path, missing_ok=True)

    def run(self, argv: Sequence[str], **kw) -> Result:
        self._check_survivor()
        try:
            return self.proc.run(argv, **kw)
        except ProcessError as error:
            pid = error.pid
            if pid is None:
                raise
            born = self.proc.birth(pid)
            if born is not None or self.proc.pid_alive(pid):
                with suppress(OSError):
                    self.files.write_atomic(self.path, f"{pid} {int(float(born)) if born is not None else '-'}")
            raise
