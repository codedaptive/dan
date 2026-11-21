from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_remove_worktree(t: Team, args):
    """Remove a finished request worktree and delete its branch, once its work is on the lane
    (tip, Worktree trailer or content). Refuses otherwise: the work stays."""
    team = host.load_team(t)
    lw = host.lane_worktree(t, team, args.lane)
    lb, b = t.prefix + args.lane, args.branch
    if not b.startswith("worktree-"):
        host.sys.exit(f"only request worktree branches (worktree-*) are removed this way, not '{b}'")
    if host.git(t.repo, "rev-parse", "--verify", "-q", f"refs/heads/{b}", check=False).returncode:
        host.sys.exit(f"no branch '{b}'")
    if not host._in_lane(t, lb, b, b.removeprefix("worktree-")):
        sup = getattr(args, "superseded_by", "")
        landed_sup = sup and host.git(t.repo, "merge-base", "--is-ancestor", sup, lb, check=False).returncode == 0
        if not landed_sup:
            host.sys.exit(f"{b} has work that is not on {lb}; it stays. Accept it first: "
                     f"`{t.cmd('accept')} {args.lane} {b} -f <feature> -m ...`, or, if a later lead redid this "
                     f"work and that is on {lb}: `{t.cmd('remove-worktree')} {args.lane} {b} --superseded-by <its commit on {lb}>`")
        host.say_line(f"{b}: superseded by {sup}, which is on {lb}")
    wt = host._worktree_of(t, b)
    if wt and wt.exists():
        if wt.resolve() == host.Path(lw).resolve():
            host.sys.exit(f"{b} is checked out in the lane's own worktree; not removing it")
        if host.git(wt, "status", "--porcelain", "--untracked-files=no").stdout.strip():
            host.sys.exit(f"{wt} has uncommitted changes; they stay, and so does the worktree")
        r = host.git(t.repo, "worktree", "remove", "--force", wt, check=False)   # --force: untracked build output only
        if r.returncode:
            host.sys.exit(f"{wt} was left in place: {r.stderr.strip()}")
    host.git(t.repo, "worktree", "prune", check=False)
    host.git(t.repo, "branch", "-D", b)
    if t.backup and host.git(t.repo, "remote", "get-url", "origin", check=False).returncode == 0:
        host.git(t.repo, "push", "-q", "origin", "--delete", b, check=False)
    print(f"removed {wt or '(no worktree)'} and branch {b}")
