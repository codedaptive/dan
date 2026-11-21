from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _in_lane(t, lb, branch, wid):
    """The branch's work is on lane branch lb: its tip is in lb, a squash with the trailer
    `Worktree: <wid>` is in lb, or lb holds the branch's version of every file it changed."""
    tip = host.out(t.repo, "rev-parse", f"refs/heads/{branch}")
    if host.git(t.repo, "merge-base", "--is-ancestor", tip, lb, check=False).returncode == 0:
        return True
    trailers = host.out(t.repo, "log", lb, "--since=60.days", "--format=%(trailers:key=Worktree,valueonly)").split()
    if wid in trailers:
        return True
    base = host.git(t.repo, "merge-base", lb, tip, check=False).stdout.strip()
    if not base:
        return False
    names = lambda a, b: set(host.out(t.repo, "diff", "--name-only", "--no-renames", a, b).splitlines())
    changed = names(base, tip)
    return not changed or not (changed & names(lb, tip))
