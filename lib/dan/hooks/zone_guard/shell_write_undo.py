"""shell_write_undo: undo one shell write outside the lane's walls, keeping a copy first (rule 1: never lose work)."""
import stat
from pathlib import Path


def _quarantine_file(ctx, root: Path, rel: str, quarantine: Path) -> str:
    """Copy the new untracked file rel to quarantine/<rel>, then remove it."""
    keep = quarantine / rel
    ctx.ports.files.ensure_folder(keep.parent)
    ctx.ports.files.copy_metadata_and_bytes(root / rel, keep, follow_symlinks=False)
    ctx.ports.files.remove(root / rel)
    return f"removed (a copy is in {quarantine})"


def _restore(ctx, root: Path, base: str, rel: str, quarantine: Path) -> str | None:
    """Save `git diff --binary <base> -- rel` as quarantine/<rel>.patch, then put rel back to base in the index and the
    worktree: checked out from base, or removed when base has no such path. None when a git call fails."""
    git, repo = ctx.ports.guarded, str(root)
    from dan.model.errors import GitError
    try:
        patch = git.patch(repo, base, paths=(rel,), binary=True)
        keep = quarantine / f"{rel}.patch"
        ctx.ports.files.ensure_folder(keep.parent)
        ctx.ports.files.write(keep, patch)
        if git.tree(repo, base, paths=(rel,)):
            git.restore(repo, (rel,), source=base)
        else:
            git.remove_files(repo, (rel,))
    except GitError:
        return None
    return f"restored to the request's base {base[:12]} (its patch is in {quarantine})"


def _undo(ctx, root: Path, base: str, rel: str, quarantine: Path) -> str:
    """Remove rel when it is a new untracked file, else restore it to base; then, when HEAD still differs from base at
    rel (the call committed it; history is never rewritten here), say so instead of "removed" or "restored"."""
    git, repo = ctx.ports.guarded, str(root)
    if not git.files(repo, paths=(rel,)) and not git.tree(repo, base, paths=(rel,)):
        done = _quarantine_file(ctx, root, rel, quarantine)
    else:
        done = _restore(ctx, root, base, rel, quarantine)
    if done is None:
        return f"left as it is, since git could not restore it to the request's base (see {quarantine})"
    if git.changed_paths(repo, base, "HEAD", paths=(rel,)):
        return (f"put back to the request's base {base[:12]} in the worktree and the index (what it held is in "
                f"{quarantine}), but HEAD still holds the commit that changed it, so the request tests' walls check "
                "will refuse it before it joins")
    return done


def shell_write_undo(ctx, root: Path, base: str, rel: str, changed_before: bool, quarantine: Path,
                     *, layout_reason: str | None = None) -> str:
    """The sentence naming rel and what was done with it: left as it is when it was changed before this call, is a
    folder (a nested repository included) or is a special file (a FIFO, socket or device: never opened or copied);
    else undone by _undo."""
    try:
        mode = ctx.ports.files.link_mode(root / rel)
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
        action = _undo(ctx, root, base, rel, quarantine)
    if layout_reason is not None:
        return f"Zone guard: this Bash call added `{rel}`, but {layout_reason}; it was {action}."
    return (f"Zone guard: this Bash call changed `{rel}`, outside the {ctx.LANE} lane's walls; it was {action}, and the "
            f"change belongs to another lane (send {ctx.ORC} a NOTE naming the file and what it needs).")
