from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _someone_inside(path: Path) -> bool:
    """A process whose working directory is in this worktree."""
    if host._CWDS is None:
        out = host.subprocess.run(["lsof", "-a", "-d", "cwd", "-Fn"], capture_output=True, text=True).stdout
        host._CWDS = [l[1:] for l in out.splitlines() if l.startswith("n")]
    root = str(path.resolve())
    return any(c == root or c.startswith(root + "/") for c in host._CWDS)
