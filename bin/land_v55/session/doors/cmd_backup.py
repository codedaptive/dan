from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_backup(t: Team, args):
    team = host.load_team(t)
    host.lane_worktree(t, team, args.lane)
    branches = [t.unit_branch(args.lane, args.feature)] if args.feature else [t.prefix + args.lane]
    if not t.backup:
        host.sys.exit("this team keeps its branches local")
    host.backup(t, *branches)
    print(f"backed up {', '.join(branches)}")
