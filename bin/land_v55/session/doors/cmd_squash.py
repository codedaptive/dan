from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_squash(t: Team, args):
    """Squash a worker's feature into one commit on its lane."""
    team = host.load_team(t)
    f = host.check_feature(args.feature)
    uw = host.unit_worktree(t, team, args.lane, f)
    lw = host.lane_worktree(t, team, args.lane)
    host.require_clean(uw)
    lb, ub = t.prefix + args.lane, t.unit_branch(args.lane, f)
    body = host.originals(uw, f"{lb}..HEAD")
    new = host.squash_onto(t, uw, lb, host.squash_message(args.message, body, [f"Feature: {f}", f"Lane: {args.lane}",
                                                                   *host.carried_trailers(uw, f"{lb}..HEAD")]))
    if new is None:
        host.sys.exit(f"{lb} has moved since this worker last pulled. Run:\n  "
                 f"{t.cmd('pull-down')} {args.lane} -f {f}")
    host.git(uw, "merge", "--no-edit", "-q", lb)       # same files: keeps the worker in step
    host.backup(t, lb, ub)
    print(f"squashed {f} into {lb} as {new[:10]} ({lw.name})")
