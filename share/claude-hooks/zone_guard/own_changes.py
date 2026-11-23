"""own_changes: the paths a v5.5 request folder changed itself (SPEC v5.5 §18's same-request input rule).

It gathers the request's record, <team>/land/wo/<name>.json, checks it against the folder with read_request_record,
and hands the reference rule and the jj read to share/codeteam_own_files.py, with the hook's bound on jj.
"""
import json
from pathlib import Path

import zone_guard.config  # noqa: F401  (before codeteam_own_files: it puts share/ on sys.path)
from codeteam_own_files import codeteam_own_files
from read_request_record import read_request_record
from zone_guard.config import TEAM_ROOT

_JJ_SECONDS = 10   # a pretool hook holds the agent's tool call while jj runs, so jj gets a bound


def own_changes(root: Path) -> list[str] | None:
    """The repo-relative paths request folder root changed itself, or None when its record is bad, codeteam_own_files
    refuses it, or jj log exits non-zero. A jj that cannot start or runs past the timeout raises, and the caller
    refuses."""
    record = TEAM_ROOT / "land" / "wo" / f"{root.name}.json"
    if read_request_record(record, root)[2]:
        return None
    return codeteam_own_files(root, json.loads(record.read_text()), timeout=_JJ_SECONDS)
