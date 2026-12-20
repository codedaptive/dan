from __future__ import annotations

from dataclasses import dataclass

from dan.model.terminal_status import TerminalStatus


@dataclass(frozen=True)
class Terminal:
    address: str
    name: str | None
    cwd: str
    argv: tuple[str, ...]
    labels: dict[str, str]
    state: str
    status: TerminalStatus | None = None
    turn: int = 0
    exit_code: int | None = None
    reason: str | None = None
    pid: int | None = None

    @classmethod
    def from_record(cls, record: dict) -> Terminal:
        return cls(record["address"], record.get("name"), record["cwd"], tuple(record["argv"]),
                   record["labels"], record["state"], TerminalStatus.effective(record.get("status"), record.get("records")),
                   record.get("turn", 0), record.get("exit_code"), record.get("reason"), record.get("pid"))
