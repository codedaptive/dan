from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_sweep_accepted(t: Team, args):
    """One at a time per team (2026-11-04): every push-up and approve starts one in the background, and an
    `xargs codeteam approve` over a set of features started 220 at once (load 416, herdr unreachable). A sweep
    that finds one running leaves a mark and exits; the running one sweeps again while a mark is there."""
    if args.dry_run:
        host.sweep_landed_worktrees(t, host.load_team(t), True, only_lane=args.lane)
        return
    import fcntl
    lock_path = host.registry_file(t).parent / "sweep-accepted.lock"
    again = host.registry_file(t).parent / "sweep-accepted.again"
    fd = open(lock_path, "a")
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        again.touch()
        return
    while True:
        again.unlink(missing_ok=True)
        host.sweep_landed_worktrees(t, host.load_team(t), False, only_lane="")
        if not again.exists():
            break
