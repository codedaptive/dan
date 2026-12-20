from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TerminalStatus:
    state: str
    kind: str | None = None
    app: str = ""
    progress: int | None = None
    title: str = ""
    msg: str = ""

    @classmethod
    def from_record(cls, record: dict | None) -> TerminalStatus | None:
        if record is None:
            return None
        return cls(record["state"], record.get("kind"), record.get("app", ""), record.get("progress"),
                   record.get("title", ""), record.get("msg", ""))

    @classmethod
    def effective(cls, status: dict | None, records: dict | None) -> TerminalStatus | None:
        if status is None:
            status = next((r for r in (records or {}).values() if r["state"] == "blocked"), None)
        return cls.from_record(status)
