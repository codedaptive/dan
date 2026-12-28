from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from collections.abc import Callable

from dan.model.errors import ProcessError
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.ports.proc import Proc
from dan.team.record_seat_fault import record_seat_fault

from .codex_pane_transport import CodexPaneTransport


@dataclass(frozen=True)
class CodexQueueTransport:
    codex: str | None
    thread: str | None
    proc: Proc
    clock: Clock
    pane: CodexPaneTransport
    files: Files
    fault_path: Path | None
    folder: str
    log: Callable[[str], None]
    orchestrator: str
    send: Callable[[str, str], object]

    def deliver(self, agent_name: str, text: str) -> None:
        if self._queued(agent_name, text):
            return
        record_seat_fault(self.files, self.clock, self.fault_path, reason="codex-queue-failed", folder=self.folder,
                          log=self.log, who=agent_name, orchestrator=self.orchestrator, send=self.send)
        self.pane.deliver(agent_name, text)

    def _queued(self, agent_name: str, text: str) -> bool:
        if not self.codex or not self.thread:
            self.log(f"{agent_name}: codex queue unavailable (binary {self.codex!r}, thread {self.thread!r})")
            return False
        try:
            result = self.proc.run([self.codex, "queue", "--thread", self.thread, "--message", text], timeout=30)
        except (OSError, ProcessError) as exc:
            self.log(f"{agent_name}: codex queue failed to start: {exc}")
            return False
        if result.returncode:
            self.log(f"{agent_name}: codex queue exited {result.returncode}")
            return False
        return True
