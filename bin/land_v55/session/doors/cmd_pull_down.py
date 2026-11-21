from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_pull_down(t: Team, args):
    """exchange (lab: base) -> lane; or, with -f, lane -> worker."""
    host.refuse_if_landing(t, "pull-down")
    team = host.load_team(t)
    if args.feature:
        wt = host.unit_worktree(t, team, args.lane, host.check_feature(args.feature))
        src = t.prefix + args.lane
    else:
        wt = host.lane_worktree(t, team, args.lane)
        src = t.target
    host.require_clean(wt)
    r = host.git(wt, "merge", "--no-edit", "-q", src, check=False)
    if r.returncode:
        files = host.out(wt, "diff", "--name-only", "--diff-filter=U")
        host.sys.exit(f"merge of {src} has conflicts in:\n{files}\n"
                 "Resolve them and commit, or run `git merge --abort`.")
    print(f"{host.head_branch(wt)} is up to date with {src}")
