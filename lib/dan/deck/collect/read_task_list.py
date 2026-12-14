"""One Claude Code task list read from disk, for the deck.

Claude Code keeps a list's tasks as one JSON file per task in `<tasks root>/<list id>/`, beside a `.lock` and
other non-JSON files, which are not read. Nothing here writes or locks; a task file that cannot be read, is not
JSON or is not a JSON object is skipped.
"""
import json
from typing import Any

# The task states Claude Code writes; anything else shows as "?".
_STATUSES = ("pending", "in_progress", "completed")


def _task(ports, file: Any) -> dict[str, str] | None:
    try:
        data = json.loads(ports.files.read_text(file))
    except (OSError, ValueError, RecursionError):  # RecursionError: deep nesting on Pythons whose json recurses
        return None
    if not isinstance(data, dict):
        return None
    tid = data.get("id")
    status = data.get("status")
    return {"id": file.stem if tid is None else str(tid), "subject": str(data.get("subject") or ""),
            "status": status if status in _STATUSES else "?"}


def _order(task: dict[str, str]) -> tuple[int, int, str]:
    # Claude Code numbers its tasks 1, 2, ...: those sort as numbers, before any id that is not one.
    tid = task["id"]
    # isascii: str.isdigit also accepts digits such as "²" that int() refuses. The length cap keeps int() far under
    # Python's 4300-digit limit, past which it raises; a longer all-digit id sorts with the ids that are not numbers.
    numeric = tid.isascii() and tid.isdigit() and len(tid) <= 18
    return (0, int(tid), "") if numeric else (1, 0, tid)


def read_task_list(ports, root: Any, list_id: str) -> list[dict[str, str]]:
    """The tasks of `root / list_id`, each {"id", "subject", "status"}, numeric ids of up to 18 digits ascending,
    then the rest by id as text; [] when the folder is missing. A file that cannot be read or is not a JSON
    object is skipped."""
    folder = root / list_id
    if not ports.files.is_dir(folder):
        return []
    return sorted((t for t in (_task(ports, f) for f in ports.files.glob(folder, '*.json')) if t is not None), key=_order)
