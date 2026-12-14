"""The tasks of the named lists under ~/.claude/tasks."""
from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from dan.ports.files import Files


def read_lists(ids: Iterable[str], files: Files, root: Path) -> dict[str, list[dict[str, Any]]]:
    """{list id: its tasks}, each {"id", "subject", "description", "status", "blockedBy", "mtime"} with ids as
    str and mtime the file's st_mtime. A missing folder is an empty list; a file that cannot be read or is not
    a JSON object is skipped."""
    return {i: _read_list(root / i, files) for i in ids}


def _read_list(folder: Path, files: Files) -> list[dict[str, Any]]:
    tasks = []
    try:
        names = files.list_folder(folder)
    except OSError:
        return []
    for name in sorted(names):
        if not name.endswith(".json"):
            continue
        path = folder / name
        try:
            data = json.loads(files.read_text(path))
            mtime = files.info(path).mtime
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
