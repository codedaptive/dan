"""shell_writes_record: before a lane's Bash call runs in its Wuji request folder, record what the request has changed
so far, for shell_writes_check to compare after the call (SPEC v5.5 §18.2-18.3).

Only a request folder is recorded (wuji_folder names it "request"); a zone or attempt folder gets no record, so its
calls are not checked. The record is <LANE_DIR>/ledger/shell-writes/<tool_use_id>.json, written whole (a temporary
file, then os.replace): the worktree's root, its request base, its HEAD, and a stamp (path_stamp: a content hash, a
marker for a missing path, a folder or a special file) of each path git_changes names. Cost: one request_base, one
`git rev-parse HEAD` and one git_changes (which reads request_base again) per Bash call in a lane's request folder,
plus hashing each path the request has changed so far. The limits are shell_writes_check's.
"""
import json

from dan.model.errors import GitError
from dan.hooks.zone_guard.git_changes import git_changes
from dan.hooks.zone_guard.in_lane_scratch import in_lane_scratch
from dan.hooks.zone_guard.lane_copy import lane_copy
from dan.hooks.zone_guard.path_stamp import path_stamp
from dan.hooks.zone_guard.request_base import request_base
from dan.hooks.zone_guard.shell_writes_folder import shell_writes_folder
from dan.hooks.zone_guard.worktree_root import worktree_root
from dan.hooks.zone_guard.wuji_folder import wuji_folder


def _record(ctx, d) -> dict | None:
    """The record for call d, or None when there is nothing to check after it: the call's worktree is not this
    lane's Wuji request folder, or its request base or changed paths cannot be read."""
    root = worktree_root(ctx, ctx.ports.files.realpath(d.get("cwd") or ctx.cwd))
    # Only the lane's own worktrees, and never a clone kept in its scratchpad or ledger, whose walls are not the lane's.
    if root is None or not ctx.ports.files.exists(root / '.git') or not lane_copy(ctx, str(root)) or in_lane_scratch(ctx, str(root)):
        return None
    if wuji_folder(ctx, root) != "request":
        return None
    base = request_base(ctx, root)
    changed = git_changes(ctx, root) if base else None
    if changed is None:
        return None
    try:
        head = ctx.ports.guarded.resolve(str(root))
    except GitError as error:
        if error.code != 128:
            raise
        head = None  # Keep the pair so the post-tool check logs the skip.
    return {"root": str(root), "base": base, "head": head, "paths": {rel: path_stamp(ctx, root / rel) for rel in changed}}


def shell_writes_record(ctx, d) -> None:
    """Write the record for a Bash call of a lane session or its agents. Prints nothing and never raises: a call
    whose record cannot be made or written is recorded nothing, and so checked nothing."""
    folder = shell_writes_folder(ctx, d.get("tool_use_id"))
    if d.get("tool_name") != "Bash" or not (ctx.SWT and ctx.LANE) or folder is None:
        return
    try:
        record = _record(ctx, d)
        if record is None:
            return
        ctx.ports.files.ensure_folder(folder)
        ctx.ports.files.write_atomic(folder / f"{d['tool_use_id']}.json", json.dumps(record), mode=0o600)
    except Exception:
        return
