import json
from pathlib import Path

from dan.model.errors import FileError
from dan.ports.files import Files


def read_zit_holder(files: Files, path: Path) -> tuple[int, str] | None:
    try:
        record = json.loads(files.read_text(path, errors="replace"))
    except (FileError, ValueError, RecursionError):
        return None
    if not isinstance(record, dict) or not isinstance(record.get("pid"), int):
        return None
    command = record.get("command")
    return record["pid"], command if isinstance(command, str) else ""
