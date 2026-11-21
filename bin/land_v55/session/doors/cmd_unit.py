from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


# ---- workers
def cmd_unit(t: Team, args):
    """A worker worktree for one feature, cut from the lane branch."""
    team = host.load_team(t, write=True)
    f = host.check_feature(args.feature)
    host.lane_worktree(t, team, args.lane)
    wt = t.unit_wt(args.lane, f)
    import contextlib
    with contextlib.redirect_stdout(host.sys.stderr):    # stdout carries only the path
        host.ensure_worktree(t, team, wt, branch=t.unit_branch(args.lane, f), start=t.prefix + args.lane)
        host.provision_claude(t, wt, t.ledger(args.lane) / "memory")
    rec = host.feature_rec(team, f)
    if args.lane not in rec["lanes"]:
        rec["lanes"].append(args.lane)
    host.save_json(t.team_file, team)
    print(wt)
