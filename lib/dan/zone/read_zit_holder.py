import json
from pathlib import Path

from dan.model.errors import FileError
from dan.model.lock_holder_pid import lock_holder_pid
from dan.ports.files import Files


def read_zit_holder(files: Files, path: Path) -> tuple[int, str] | None:
    try:
        text = files.read_text(path, errors="replace")
    except FileError:
        return None
    pid = lock_holder_pid(text)
    if pid is None:
        return None
    command = json.loads(text).get("command")
    return pid, command if isinstance(command, str) else ""
