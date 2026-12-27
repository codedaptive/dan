"""shell_writes_check: after a lane's Bash call in its Wuji request folder, find the paths it changed there and undo
those outside the lane's walls (SPEC v5.5 §18.2-18.3). A zone or attempt folder has no record, so it is not checked.

The pretool check reads shell words; what a program writes (a script, a binary, any interpreter) it cannot read. This
check judges what the call did instead: shell_writes_record kept, before the call, the request base, HEAD and the
request's changed paths (git_changes) with a content stamp of each; after it, git_changes is taken again in the
recorded root (the call may have cd'd) and a path is the call's when it is new in that set, or was in the recorded
set with another stamp now (gone from the set included). Each such path G1 would refuse (shell_writes_outside) is
undone by shell_write_undo: a copy goes first to <LANE_DIR>/ledger/shell-writes/quarantine/<tool_use_id>/, then a new
untracked file is removed and a tracked path restored to the recorded request base; a path changed before the call, a
folder, a nested repository or a special file (a FIFO, socket or device) is left and named, and a path the call also
committed is named as still in HEAD. The answer blocks with one sentence per path. When the recorded root's Wuji record
cannot be read after the call, or shared's folder record reader refuses it, the answer blocks naming that file and
nothing is judged or undone (SPEC v5.5 §8).

Cost: git_changes twice per Bash call in a lane's request folder (here and in shell_writes_record), plus one
request_base and one `git merge-base --is-ancestor` here, and hashing the paths the request has changed; for a path
outside the walls, the walls' own reads (lane_rule) and, on a team with a generated table, generated_write's
git_changes.

Named limits: an out-of-cone skip-worktree file in a sparse folder is not in git's answer, so a write to one is not
seen; a write into another worktree (`cd /other`, `make -C`, an absolute path) is not seen, since only the call's own
worktree is read; an ignored file is not seen either; a process the call starts that writes after the call returns is
not seen; another call's writes in the same worktree during this call are counted as this call's; a call after which
git_changes cannot answer though the Wuji record still names a request folder of this lane (the call made a merge,
say) is checked by nothing; a call during which the request base moved, or HEAD moved to a commit that does not hold
the recorded HEAD (a reset or rebase, say), or after which the Wuji record no longer names a request folder of this
lane (the call removed it, say), is not checked and is logged as skipped. A rewrite of the worktree alone during a
call that moves neither HEAD nor the base (a checkout of another commit's files, say) is still judged against the
recorded set. G1 still catches what this misses: it judges every path the request lands (SPEC v5.5 §18.2-18.3).
"""
import json
from pathlib import Path

from dan.model.errors import GitError
from dan.hooks.zone_guard.git_changes import git_changes
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.path_stamp import path_stamp
from dan.hooks.zone_guard.request_base import request_base
from dan.hooks.zone_guard.shell_write_undo import shell_write_undo
from dan.hooks.zone_guard.shell_writes_folder import shell_writes_folder
from dan.hooks.zone_guard.shell_writes_outside import shell_writes_outside
from dan.hooks.zone_guard.shell_writes_unplaced import shell_writes_unplaced
from dan.hooks.zone_guard.wuji_fault import WujiFault
from dan.hooks.zone_guard.wuji_folder import wuji_folder


def _take_record(ctx, folder: Path, tool_use_id: str) -> dict | None:
    """The record for the call, deleted once read and before it is parsed, so a record that is not a JSON object is
    gone too; None when there is none, it cannot be read, or it is not a JSON object."""
    path = folder / f"{tool_use_id}.json"
    try:
        text = ctx.ports.files.read_bytes(path)
        ctx.ports.files.remove(path)
        record = json.loads(text)
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) else None


def _moved(ctx, root: Path, record: dict) -> bool:
    """True when the request base is no longer the recorded one, or HEAD is not the recorded HEAD or a commit that
    holds it: the recorded set no longer describes the folder, so the call cannot be judged against it."""
    head = record.get("head")
    if request_base(ctx, root) != record["base"] or not head:
        return True
    try:
        return not ctx.ports.guarded.is_ancestor(str(root), head, "HEAD")
    except GitError as error:
        if error.code != 128:
            raise
        return True


def shell_writes_check(ctx, d) -> str | None:
    """The block reason for Bash call d of a lane session or its agents, one sentence per path it changed outside the
    walls, after undoing them, or the fault of the folder's Wuji record, with nothing undone, when that record cannot
    be read after the call. None when the call changed nothing outside the walls, has no shell-write record, left
    changes git_changes cannot answer, or (logged as a skip) moved HEAD or the request base, or left the folder with no
    Wuji record naming a request folder of this lane."""
    folder = shell_writes_folder(ctx, d.get("tool_use_id"))
    if d.get("tool_name") != "Bash" or not (ctx.SWT and ctx.LANE) or folder is None:
        return None
    record = _take_record(ctx, folder, d["tool_use_id"])
    if record is None:
        return None
    root, base, before = Path(record["root"]), record["base"], record["paths"]
    kind = wuji_folder(ctx, root)
    if isinstance(kind, WujiFault):
        reason = f"Bash in `{root}`: {kind.refusal}"
        log(ctx, "block", reason)
        return reason
    if kind != "request":
        log(ctx, "skip", "The folder's Wuji record no longer names a request folder of this lane after the call, so "
                    "the call was not checked; the request tests still judge every path the request "
                    "lands.")
        return None
    after = git_changes(ctx, root)
    if after is None:
        return None
    if _moved(ctx, root, record):
        log(ctx, "skip", "HEAD or the request base moved during the call, so it was not checked; the request tests "
                    "still judge every path the request lands.")
        return None
    changed = sorted(rel for rel in set(after) | set(before) if path_stamp(ctx, root / rel) != before.get(rel))
    outside = shell_writes_outside(ctx, root, changed)
    unplaced = shell_writes_unplaced(ctx, root, base, changed, excluded=set(outside).union(before))
    if not outside and not unplaced:
        return None
    quarantine = folder / "quarantine" / d["tool_use_id"]
    reason = " ".join(shell_write_undo(ctx, root, base, rel, rel in before, quarantine,
                                       layout_reason=unplaced.get(rel)) for rel in (*outside, *unplaced))
    log(ctx, "block", reason)
    return reason
