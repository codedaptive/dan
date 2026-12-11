from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def remove_inside(base: Path, entry: Path, dry_run: bool) -> bool:
    """Remove `entry` only when it sits inside `base` after resolving the parent;
    a link is removed as a link, never followed."""
    base_r = base.resolve()
    if entry.parent.resolve() != base_r:
        return False
    if dry_run:
        return True
    if entry.is_dir() and not entry.is_symlink():
        host.shutil.rmtree(entry, ignore_errors=True)
    else:
        entry.unlink(missing_ok=True)
    return True
