from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def sweep_orphan_worktrees(t: Team, team, dry_run: bool):
    """Remove folders in a lane's directory that were worktrees git has already
    unregistered: a .git file whose gitdir no longer exists."""
    for n in team["lanes"]:
        d = t.lane_dir(n)
        if not d.is_dir():
            continue
        for entry in d.iterdir():
            g = entry / ".git"
            if entry.is_symlink() or not entry.is_dir() or not g.is_file():
                continue
            line = g.read_text().strip()
            if not line.startswith("gitdir:"):
                continue
            if host.Path(line.split(":", 1)[1].strip()).exists():
                continue
            if host.remove_inside(d, entry, dry_run):
                host.say_line(f"{n}: {'would remove' if dry_run else 'removed'} unregistered worktree folder {entry.name}")
