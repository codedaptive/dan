from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _last_activity(path: Path) -> float:
    """Newest of: the HEAD commit, any uncommitted file (in a jj workspace, deleted ones
    left out), and the build folders two levels down (a build adds files there)."""
    times = [0.0]
    # Its .git file is written when the worktree is made: a new worktree on an old
    # commit is new, not idle (2026-10-21: three just-made lead worktrees swept).
    try:
        times.append((path / ".git").lstat().st_mtime)
    except OSError:
        pass
    r = host.subprocess.run(["git", "-C", str(path), "log", "-1", "--format=%ct"], capture_output=True, text=True)
    if r.stdout.strip().isdigit():
        times.append(float(r.stdout.strip()))
    st = host.subprocess.run(["git", "-C", str(path), "status", "--porcelain", "--untracked-files=normal"],
                        capture_output=True, text=True).stdout
    lines = st.splitlines()
    if (path / ".jj").is_dir():
        # A sparse jj workspace lists every path outside its sparse set as deleted; those
        # have no mtime and would fill the cap before the edited files.
        lines = [l for l in lines if "D" not in l[:2]]
    for line in lines[:500]:
        f = path / line[3:].split(" -> ")[-1].strip('"')
        try:
            times.append(f.lstat().st_mtime)
        except OSError:
            pass
    for d in host._build_dirs(path):
        for x in [d, *d.iterdir()]:
            try:
                times.append(x.lstat().st_mtime)
                if x.is_dir() and not x.is_symlink():
                    times += [y.lstat().st_mtime for y in x.iterdir()]
            except OSError:
                pass
    return max(times)
