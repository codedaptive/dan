from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def clean_git_locks(repo: Path):
    """LIFTED (micro-wormhole.py clean_git_locks): stale index.lock and
    HEAD.lock left by a crashed git process block every later command.
    Adapted: called only on worktrees codeteam created, and only locks
    older than five minutes are removed, so a running command keeps its lock.
    """
    gd = host.Path(host.out(repo, "rev-parse", "--absolute-git-dir"))
    for name in ("index.lock", "HEAD.lock"):
        p = gd / name
        if p.exists() and host.time.time() - p.stat().st_mtime > 300:
            p.unlink()
            host.say_line(f"cleaned stale lock {p}")
