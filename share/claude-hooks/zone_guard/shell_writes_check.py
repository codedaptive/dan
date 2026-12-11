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
committed is named as still in HEAD. The answer blocks with one sentence per path.

Cost: git_changes twice per Bash call in a lane's request folder (here and in shell_writes_record), plus one
request_base and one `git merge-base --is-ancestor` here, and hashing the paths the request has changed; for a path
outside the walls, the walls' own reads (lane_rule) and, on a team with a generated table, generated_write's
git_changes, and one `ccjin status` when a receipt-shaped path is among them, plus one `git cat-file` for each
removed one.

Named limits: an out-of-cone skip-worktree file in a sparse folder is not in git's answer, so a write to one is not
seen; a write into another worktree (`cd /other`, `make -C`, an absolute path) is not seen, since only the call's own
worktree is read; an ignored file is not seen either; a process the call starts that writes after the call returns
is not seen; another call's writes in the same worktree during this call are counted as this call's; a call after
which git_changes cannot answer (the call made a merge, say) is checked by nothing; a call during which the request
base moved, or HEAD moved to a commit that does not hold the recorded HEAD (a reset or rebase, say), is not checked
and is logged as skipped. A rewrite of the worktree alone during a call that moves neither HEAD nor the base (a
checkout of another commit's files, say) is still judged against the recorded set. G1 still catches what this misses:
it judges every path the request lands (SPEC v5.5 §18.2-18.3).
"""
import json
from pathlib import Path

from zone_guard.config import LANE, SWT
from zone_guard.git_changes import git_changes
from zone_guard.guard_git import guard_git
from zone_guard.log import log
from zone_guard.path_stamp import path_stamp
from zone_guard.request_base import request_base
from zone_guard.shell_write_undo import shell_write_undo
from zone_guard.shell_writes_folder import shell_writes_folder
from zone_guard.shell_writes_outside import shell_writes_outside


def _take_record(folder: Path, tool_use_id: str) -> dict | None:
    """The record for the call, deleted once read and before it is parsed, so a record that is not a JSON object is
    gone too; None when there is none, it cannot be read, or it is not a JSON object."""
    path = folder / f"{tool_use_id}.json"
    try:
        text = path.read_bytes()
        path.unlink()
        record = json.loads(text)
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) else None


def _moved(root: Path, record: dict) -> bool:
    """True when the request base is no longer the recorded one, or HEAD is not the recorded HEAD or a commit that
    holds it: the recorded set no longer describes the folder, so the call cannot be judged against it."""
    head = record.get("head")
    return (request_base(root) != record["base"] or not head
            or guard_git(root, "merge-base", "--is-ancestor", head, "HEAD") is None)


def shell_writes_check(d) -> str | None:
    """The block reason for Bash call d of a lane session or its agents, one sentence per path it changed outside the
    walls, after undoing them; None when the call changed nothing outside them, has no record, cannot be read, or
    moved HEAD or the request base (logged as a skip)."""
    folder = shell_writes_folder(d.get("tool_use_id"))
    if d.get("tool_name") != "Bash" or not (SWT and LANE) or folder is None:
        return None
    record = _take_record(folder, d["tool_use_id"])
    if record is None:
        return None
    root, base, before = Path(record["root"]), record["base"], record["paths"]
    after = git_changes(root)
    if after is None:
        return None
    if _moved(root, record):
        log("skip", "HEAD or the request base moved during the call, so it was not checked; G1 still judges what "
                    "the request lands.")
        return None
    changed = sorted(rel for rel in set(after) | set(before) if path_stamp(root / rel) != before.get(rel))
    outside = shell_writes_outside(root, changed)
    if not outside:
        return None
    quarantine = folder / "quarantine" / d["tool_use_id"]
    reason = " ".join(shell_write_undo(root, base, rel, rel in before, quarantine) for rel in outside)
    log("block", reason)
    return reason
