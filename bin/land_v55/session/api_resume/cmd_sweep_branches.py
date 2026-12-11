from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_sweep_branches(t: Team, args):
    n = host.sweep_landed_branches(t, host.load_team(t), args.dry_run)
    print(f"{n} landed branch{'es' if n != 1 else ''} {'would be ' if args.dry_run else ''}deleted")
