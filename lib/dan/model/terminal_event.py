from __future__ import annotations

from dataclasses import dataclass

from dan.model.terminal_status import TerminalStatus


@dataclass(frozen=True)
class TerminalEvent:
    seq: int
    type: str
    terminal: str | None = None
    status: TerminalStatus | None = None
    turn: int | None = None
    state: str | None = None
    exit_code: int | None = None
    reason: str | None = None
    labels: dict[str, str] | None = None

    @classmethod
    def from_notification(cls, notification: dict) -> TerminalEvent:
        params = notification["params"]
        if notification["method"] == "missed":
            return cls(params["seq"], "missed")
        event = params["type"]
        fields = (params["seq"], event, params.get("terminal"))
        data = params.get("data")
        match event:
            case "status":
                return cls(*fields, status=TerminalStatus.effective(data.get("status"), data.get("records")))
            case "turn":
                return cls(*fields, turn=data["turn"], state=data["state"])
            case "finished" | "lost":
                return cls(*fields, exit_code=data.get("exit_code"), reason=data["reason"])
            case "labels":
                return cls(*fields, labels=data["labels"])
            case _:
                return cls(*fields)
