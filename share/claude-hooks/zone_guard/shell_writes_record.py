"""shell_writes_record: before a lane's Bash call runs, record what its request folder has changed so far, for
shell_writes_check to compare after the call (SPEC v5.5 §18.2-18.3).

The record is <LANE_DIR>/ledger/shell-writes/<tool_use_id>.json, written whole (a temporary file, then os.replace):
the worktree's root, its request base, and a stamp (path_stamp: a content hash, a marker for a missing path, a
folder or a special file) of each path git_changes names. Cost: one request_base and one git_changes (which reads request_base again)
per Bash call in a lane's git worktree, plus hashing each path the request has changed so far. The limits are
shell_writes_check's.
"""
import json
import os
import tempfile
from pathlib import Path

from zone_guard.config import LANE, SWT
from zone_guard.git_changes import git_changes
from zone_guard.in_lane_scratch import in_lane_scratch
from zone_guard.lane_copy import lane_copy
from zone_guard.path_stamp import path_stamp
from zone_guard.request_base import request_base
from zone_guard.shell_writes_folder import shell_writes_folder
from zone_guard.worktree_root import worktree_root


def _record(d) -> dict | None:
    """The record for call d, or None when there is nothing to check after it."""
    root = worktree_root(os.path.realpath(d.get("cwd") or os.getcwd()))
    # Only the lane's own worktrees, and never a clone kept in its scratchpad or ledger, whose walls are not the lane's.
    if root is None or not (root / ".git").exists() or not lane_copy(str(root)) or in_lane_scratch(str(root)):
        return None
    base = request_base(root)
    changed = git_changes(root) if base else None
    if changed is None:
        return None
    return {"root": str(root), "base": base, "paths": {rel: path_stamp(root / rel) for rel in changed}}


def shell_writes_record(d) -> None:
    """Write the record for a Bash call of a lane session or its agents. Prints nothing and never raises: a call
    whose record cannot be made or written is recorded nothing, and so checked nothing."""
    folder = shell_writes_folder(d.get("tool_use_id"))
    if d.get("tool_name") != "Bash" or not (SWT and LANE) or folder is None:
        return
    tmp = None
    try:
        record = _record(d)
        if record is None:
            return
        folder.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=".record-")
        with os.fdopen(fd, "w") as f:
            json.dump(record, f)
        os.replace(tmp, folder / f"{d['tool_use_id']}.json")
    except Exception:   # the contract: a failure records nothing and the call goes on unchecked
        if tmp is not None:
            Path(tmp).unlink(missing_ok=True)
