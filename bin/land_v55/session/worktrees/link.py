from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def link(dst: Path, src: Path, quiet=False) -> bool:
    """Make dst a symlink to src. True when it made or replaced the link; False when it was already
    right or a real file or folder is in place (that one is left alone, and warned about unless quiet)."""
    if dst.is_symlink():
        if host.Path(host.os.readlink(dst)) == src:
            return False
        dst.unlink()
    elif dst.exists():
        if not quiet:
            host.warn(f"{dst} is a real file or folder; left in place")
        return False
    dst.symlink_to(src)
    return True
