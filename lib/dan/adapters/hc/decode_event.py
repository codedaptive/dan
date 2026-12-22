from dan.adapters.hc.decode_status import decode_status
from dan.model.terminal_event import TerminalEvent


def decode_event(notification: dict) -> TerminalEvent:
    params = notification["params"]
    if notification["method"] == "missed":
        return TerminalEvent(params["seq"], "missed")
    event = params["type"]
    fields = (params["seq"], event, params.get("terminal"))
    data = params.get("data")
    match event:
        case "status":
            return TerminalEvent(*fields, status=decode_status(data.get("status"), data.get("records")))
        case "turn":
            return TerminalEvent(*fields, turn=data["turn"], state=data["state"])
        case "finished" | "lost":
            return TerminalEvent(*fields, exit_code=data.get("exit_code"), reason=data["reason"])
        case "labels":
            return TerminalEvent(*fields, labels=data["labels"])
        case _:
            return TerminalEvent(*fields)
