"""shell_write_undo: undo one shell write outside the lane's walls, keeping a copy first (rule 1: never lose work)."""
import os
import shutil
import stat
from pathlib import Path

from zone_guard.config import LANE, ORC
from zone_guard.guard_git import guard_git


def _quarantine_file(root: Path, rel: str, quarantine: Path) -> str:
    """Copy the new untracked file rel to quarantine/<rel>, then remove it."""
    keep = quarantine / rel
    keep.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(root / rel, keep, follow_symlinks=False)
    os.unlink(root / rel)
    return f"removed (a copy is in {quarantine})"


def _restore(root: Path, base: str, rel: str, quarantine: Path) -> str | None:
    """Save `git diff --binary <base> -- rel` as quarantine/<rel>.patch, then put rel back to base in the index and the
    worktree: checked out from base, or removed when base has no such path. None when a git call fails."""
    patch = guard_git(root, "diff", "--binary", "--no-ext-diff", "--no-textconv", "--no-relative", base, "--", rel,
                      text=False)
    if patch is None:
        return None
    keep = quarantine / f"{rel}.patch"
    keep.parent.mkdir(parents=True, exist_ok=True)
    keep.write_bytes(patch)
    if guard_git(root, "cat-file", "-e", f"{base}:{rel}") is not None:
        done = guard_git(root, "checkout", base, "--", rel)
    else:
        done = guard_git(root, "rm", "-q", "-f", "--ignore-unmatch", "--", rel)
    if done is None:
        return None
    return f"restored to the request's base {base[:12]} (its patch is in {quarantine})"


def _undo(root: Path, base: str, rel: str, quarantine: Path) -> str:
    """Remove rel when it is a new untracked file, else restore it to base; then, when HEAD still differs from base at
    rel (the call committed it; history is never rewritten here), say so instead of "removed" or "restored"."""
    if (guard_git(root, "ls-files", "-z", "--", rel) == ""
            and guard_git(root, "cat-file", "-e", f"{base}:{rel}") is None):
        done = _quarantine_file(root, rel, quarantine)
    else:
        done = _restore(root, base, rel, quarantine)
    if done is None:
        return f"left as it is, since git could not restore it to the request's base (see {quarantine})"
    # `git diff --quiet` exits non-zero when HEAD differs from base at rel, and guard_git answers None for that.
    if guard_git(root, "diff", "--quiet", "--no-ext-diff", base, "HEAD", "--", rel) is None:
        return (f"put back to the request's base {base[:12]} in the worktree and the index (what it held is in "
                f"{quarantine}), but HEAD still holds the commit that changed it, so G1 will refuse it at landing")
    return done


def shell_write_undo(root: Path, base: str, rel: str, changed_before: bool, quarantine: Path) -> str:
    """The sentence naming rel and what was done with it: left as it is when it was changed before this call, is a
    folder (a nested repository included) or is a special file (a FIFO, socket or device: never opened or copied);
    else undone by _undo."""
    try:
        mode = os.lstat(root / rel).st_mode
    except FileNotFoundError:
        mode = 0
    if changed_before:
        action = f"left as it is, since it was changed before this call (nothing of it was put in {quarantine})"
    elif stat.S_ISDIR(mode):
        action = f"left as it is, since it is a folder or a nested repository (nothing of it was put in {quarantine})"
    elif mode and not (stat.S_ISREG(mode) or stat.S_ISLNK(mode)):
        action = (f"left as it is, since it is a FIFO, socket or device, which is never opened or copied (nothing of "
                  f"it was put in {quarantine})")
    else:
        action = _undo(root, base, rel, quarantine)
    return (f"Zone guard: this Bash call changed `{rel}`, outside the {LANE} lane's walls; it was {action}, and the "
            f"change belongs to another lane (send {ORC} a NOTE naming the file and what it needs).")
