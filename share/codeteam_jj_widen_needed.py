"""widen_needed: whether a jj request folder's sparse set may lack paths its own files now need, for
codeteam_jj.widen_needed."""

import json
from pathlib import Path

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def widen_needed(folder: Path) -> bool:
    """False when folder is not a jj request folder (widen_state returns None). True when its own files cannot be read,
    it has no readable widen record (<folder>/.jj/codeteam-widen.json, a JSON object), or the record's "own_files"
    differs from the own files now. Else False. Reads no environment variable itself (the jj it runs for
    the own files reads its own)."""
    state = host.widen_state(folder)
    if state is None:
        return False
    record, own = state
    if own is None:
        return True
    try:
        widened = json.loads(record.read_text())
    except (OSError, ValueError):
        return True
    return not isinstance(widened, dict) or widened.get("own_files") != own
