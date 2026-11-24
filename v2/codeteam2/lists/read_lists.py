"""The tasks of the named lists under ~/.claude/tasks."""
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def read_lists(ids: Iterable[str]) -> dict[str, list[dict[str, Any]]]:
    """{list id: its tasks}, each {"id", "subject", "description", "status", "blockedBy", "mtime"} with ids as
    str and mtime the file's st_mtime. A missing folder is an empty list; a file that cannot be read or is not
    a JSON object is skipped."""
    root = Path.home() / ".claude" / "tasks"
    return {i: _read_list(root / i) for i in ids}


def _read_list(folder: Path) -> list[dict[str, Any]]:
    tasks = []
    for path in sorted(folder.glob("*.json")):
        try:
            data = json.loads(path.read_text())
            mtime = path.stat().st_mtime
        except (OSError, ValueError, RecursionError):  # RecursionError: deep nesting on Pythons whose json recurses
            continue
        if isinstance(data, dict):
            tasks.append({
                "id": str(data.get("id", path.stem)),
                "subject": str(data.get("subject", "")),
                "description": str(data.get("description", "")),
                "status": str(data.get("status", "")),
                "blockedBy": [str(b) for b in data.get("blockedBy", [])],
                "mtime": mtime,
            })
    return tasks
