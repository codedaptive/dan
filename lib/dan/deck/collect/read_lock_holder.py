import json
from collections.abc import Container


def read_lock_holder(text: str, alive: Container[int]) -> dict | None:
    try:
        record = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if not isinstance(record, dict):
        return None
    pid = record.get("pid")
    command = record.get("command")
    if type(pid) is not int or pid not in alive or not isinstance(command, str):
        return None
    return {"pid": pid, "command": command}
