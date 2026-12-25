"""shell_writes_record: before a lane's Bash call runs in its Wuji request folder, record what the request has changed
so far, for shell_writes_check to compare after the call (SPEC v5.5 §18.2-18.3).

Only a request folder is recorded (wuji_folder names it "request"); a zone or attempt folder gets no record, so its
calls are not checked. A folder whose Wuji record cannot be read refuses the call instead (SPEC v5.5 §8), reads
included: the guard cannot tell a Bash call that only reads from one that writes. The record is
<LANE_DIR>/ledger/shell-writes/<tool_use_id>.json, written whole (a temporary file, then os.replace): the worktree's root, its request base, its HEAD, and a stamp (path_stamp: a content hash, a
marker for a missing path, a folder or a special file) of each path git_changes names. Cost: one request_base, one
`git rev-parse HEAD` and one git_changes (which reads request_base again) per Bash call in a lane's request folder,
plus hashing each path the request has changed so far. The limits are shell_writes_check's.
"""
import json
from pathlib import Path

from dan.model.errors import GitError
from dan.hooks.zone_guard.git_changes import git_changes
from dan.hooks.zone_guard.in_lane_scratch import in_lane_scratch
from dan.hooks.zone_guard.lane_copy import lane_copy
from dan.hooks.zone_guard.path_stamp import path_stamp
from dan.hooks.zone_guard.request_base import request_base
from dan.hooks.zone_guard.shell_writes_folder import shell_writes_folder
from dan.hooks.zone_guard.worktree_root import worktree_root
from dan.hooks.zone_guard.wuji_fault import WujiFault
from dan.hooks.zone_guard.wuji_folder import wuji_folder


def _lane_worktree(ctx, d) -> Path | None:
    """The worktree call d runs in when it is one of the lane's own, else None; a clone kept in the lane's scratchpad
    or ledger, whose walls are not the lane's, is not."""
    root = worktree_root(ctx, ctx.ports.files.realpath(d.get("cwd") or ctx.cwd))
    if root is None or not ctx.ports.files.exists(root / '.git') or not lane_copy(ctx, str(root)) or in_lane_scratch(ctx, str(root)):
        return None
    return root


def _record(ctx, root: Path) -> dict | None:
    """The record for a call in the request folder root, or None when there is nothing to check after it: its request
    base or changed paths cannot be read."""
    base = request_base(ctx, root)
    changed = git_changes(ctx, root) if base else None
    if changed is None:
        return None
    try:
        head = ctx.ports.guarded.resolve(str(root))
    except GitError as error:
        if error.code != 128:
            raise
        head = None
    return {"root": str(root), "base": base, "head": head, "paths": {rel: path_stamp(ctx, root / rel) for rel in changed}}


def shell_writes_record(ctx, d) -> str | None:
    """Write the record for a Bash call of a lane session or its agents and return None; when the Wuji record of the
    lane's worktree it runs in cannot be read, return the refusal of the call instead, with or without a tool_use_id.
    Prints nothing. A call whose record cannot be made or written is recorded nothing, and so checked nothing."""
    if d.get("tool_name") != "Bash" or not (ctx.SWT and ctx.LANE):
        return None
    root = _lane_worktree(ctx, d)
    if root is None:
        return None
    kind = wuji_folder(ctx, root)
    if isinstance(kind, WujiFault):
        return f"Bash in `{root}`, reads included: {kind.refusal}"
    folder = shell_writes_folder(ctx, d.get("tool_use_id"))
    if kind != "request" or folder is None:
        return None
    try:
        record = _record(ctx, root)
        if record is not None:
            ctx.ports.files.ensure_folder(folder)
            ctx.ports.files.write_atomic(folder / f"{d['tool_use_id']}.json", json.dumps(record), mode=0o600)
    except Exception:
        pass
    return None
