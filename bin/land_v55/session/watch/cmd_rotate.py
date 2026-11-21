from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_rotate(t: Team, args):
    """Like syslog: read messages older than --hours (default 24) go into a
    .tgz in each inbox's archive/ folder. Run hourly from cron."""
    import tarfile
    team = host.load_team(t)
    names = [*t.staff(), *team["lanes"], *[a for a in t.assistants if not t.managed(a)]]
    cutoff = host.time.time() - args.hours * 3600
    total = 0
    for k in names:
        rd = t.inbox(k) / "read"
        old = [f for f in rd.glob("*.json") if f.stat().st_mtime < cutoff] if rd.exists() else []
        if not old:
            continue
        arc = t.inbox(k) / "archive"
        arc.mkdir(parents=True, exist_ok=True)
        tgz = arc / f"read-{host.datetime.now():%Y%m%d-%H%M%S}.tgz"
        with tarfile.open(tgz, "w:gz") as tf:
            for f in old:
                tf.add(f, arcname=f.name)
        for f in old:
            f.unlink()
        total += len(old)
    print(f"{t.product}: archived {total} read messages")
