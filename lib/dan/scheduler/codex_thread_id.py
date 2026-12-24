"""The Codex thread a seat's SessionStart hook recorded beside its context record."""
from __future__ import annotations

import json
from collections.abc import Mapping

from dan.paths.context_state import context_state_path

from .prepare_point import _HOME, _MANIFEST, _SWT


def codex_thread_id(files, env: Mapping[str, str], key: str) -> str | None:
    """The recorded thread id, or None when the seat's env names no record or the record is not a Codex thread."""
    if not (env.get(_SWT) or env.get(_HOME) and env.get(_MANIFEST)):
        return None
    path = context_state_path(env.get(_SWT), env.get(_HOME), env.get(_MANIFEST), key).with_suffix(".thread.json")
    try:
        record = json.loads(files.read_text(path))
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict) or record.get("harness") != "codex":
        return None
    thread = record.get("thread_id")
    return thread if isinstance(thread, str) and thread.strip() else None
