from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def sweep_land_tmp(t: Team, dry_run: bool):
    """Remove the entries of <worktree_root>/land/tmp untouched for LAND_TMP_AGE_HOURS, lock files excepted."""
    tmp = t.root / "land" / "tmp"
    if not tmp.is_dir() or tmp.is_symlink():
        return
    cutoff = host.time.time() - host.LAND_TMP_AGE_HOURS * 3600
    gone = 0
    for entry in tmp.iterdir():
        if entry.name.endswith(".lock"):
            continue
        try:
            if host.newest_mtime(entry) < cutoff and host.remove_inside(tmp, entry, dry_run):
                gone += 1
        except FileNotFoundError:
            continue
    if gone:
        host.say_line(f"land/tmp: {'would clear' if dry_run else 'cleared'} {gone} entr{'y' if gone == 1 else 'ies'} "
                 f"untouched for {host.LAND_TMP_AGE_HOURS} h")
