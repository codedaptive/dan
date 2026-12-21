from dan.model.terminal_status import TerminalStatus


def decode_status(status: dict | None, records: dict | None) -> TerminalStatus | None:
    if status is None:
        status = next((r for r in (records or {}).values() if r["state"] == "blocked"), None)
    if status is None:
        return None
    return TerminalStatus(
        status["state"], kind=status.get("kind"), app=status.get("app", ""),
        progress=status.get("progress"), title=status.get("title", ""), msg=status.get("msg", ""),
    )
