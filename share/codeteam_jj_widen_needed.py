"""widen_needed: whether a request folder's (a jj one's, or a ccwuji git one's) sparse set may be missing paths, for
codeteam_jj.widen_needed: yes when no widen has succeeded yet (no record), when its own files, the team manifest or
its commit changed since the last widen that did, or when the own files or the commit id cannot be read."""

import json
from pathlib import Path

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def widen_needed(folder: Path) -> bool:
    """False when folder is not a request folder (widen_state returns None). True when the record now cannot be read
    (own files or commit id), its widen record (<folder>/.jj/codeteam-widen.json for a jj folder,
    <git dir>/codeteam-widen.json for a ccwuji one) cannot be read as JSON, or that record is not equal to the record
    now (the own files, the digest of the manifest CODETEAM_MANIFEST names with ~ expanded, which widen_state reads
    from os.environ, and the commit id). Else False."""
    state = host.widen_state(folder)
    if state is None:
        return False
    record, now = state
    if now is None:
        return True
    try:
        return json.loads(record.read_text()) != now
    except (OSError, ValueError):
        return True
