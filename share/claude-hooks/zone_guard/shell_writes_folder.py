"""shell_writes_folder: where the shell-write check keeps its per-call records and quarantine."""
import re
from pathlib import Path

from zone_guard.config import LANE_DIR

# A Claude Code tool_use_id is letters, digits, `_` and `-`; any other id could name a path outside the folder.
_CALL_ID = re.compile(r"[A-Za-z0-9_-]+")


def shell_writes_folder(tool_use_id) -> Path | None:
    """<LANE_DIR>/ledger/shell-writes, the folder of the record <tool_use_id>.json and of quarantine/<tool_use_id>/;
    None without a lane folder or when tool_use_id is not an id of that form (missing included)."""
    if LANE_DIR is None or not isinstance(tool_use_id, str) or not _CALL_ID.fullmatch(tool_use_id):
        return None
    return LANE_DIR / "ledger" / "shell-writes"
