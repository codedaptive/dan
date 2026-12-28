import json
from collections.abc import Container

from dan.model.lock_holder_pid import lock_holder_pid


def read_lock_holder(text: str, alive: Container[int]) -> dict | None:
    pid = lock_holder_pid(text)
    if pid is None or pid not in alive:
        return None
    try:
        command = json.loads(text).get("command")
    except (ValueError, RecursionError):
        return None
    if not isinstance(command, str):
        return None
    return {"pid": pid, "command": command}
