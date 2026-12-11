from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def newest_mtime(path: Path) -> float:
    """Newest modification time in a file or tree, links not followed."""
    newest = path.lstat().st_mtime
    if path.is_dir() and not path.is_symlink():
        for root, dirs, files in host.os.walk(path, followlinks=False):
            for f in dirs + files:
                try:
                    newest = max(newest, host.os.lstat(host.os.path.join(root, f)).st_mtime)
                except FileNotFoundError:
                    pass
    return newest
