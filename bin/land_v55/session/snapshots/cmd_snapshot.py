from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_snapshot(t: Team, args):
    """A disposable run copy at REF inside the lane's folder:
    workcrews/<lane>/<repo>-<ref>-<name>, on branch snap/<lane>/<name>."""
    team = host.load_team(t, write=True)
    if args.lane not in team["lanes"]:
        host.sys.exit(f"unknown lane '{args.lane}'")
    ref = args.ref
    if not host.ref_exists(t.repo, ref):
        host.sys.exit(f"ref {ref} not found")
    name = args.name or f"run{host.datetime.now():%m%d%H%M%S}"
    path = t.lane_dir(args.lane) / f"{t.repo_name}-{host.short(ref)}-{name}"
    import contextlib
    with contextlib.redirect_stdout(host.sys.stderr):    # stdout carries only the path
        host.ensure_worktree(t, team, path, branch=f"snap/{args.lane}/{name}", start=ref)
    team.setdefault("snapshots", {})[f"{args.lane}/{name}"] = str(path)
    host.save_json(t.team_file, team)
    print(path)
