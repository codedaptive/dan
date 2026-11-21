from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def settle_launching(t, team):
    """A "launching" entry: awake with its pid once its claude runs; asleep again if
    nothing came up within LAUNCH_GRACE_MIN, so wake can try once more."""
    for n, e in sorted(host.load_json(host.registry_file(t), {}).items()):
        if e.get("state") != "launching":
            continue
        pid = host.launched_claude(t, n)
        with host.registry_txn(t) as reg:
            cur = reg.get(n, {})
            if cur.get("state") != "launching":
                continue
            if pid:
                cwd = host.launch_target(t, team, n)[0]
                sid = host.load_json(t.sessions_file, {}).get(n, {}).get("id", "")
                cur.update(state="awake", pid=pid, cwd=host.os.path.realpath(cwd), launched_at=host.time.time(), sid=sid,
                           transcript=str(host.transcript_of(host.os.path.realpath(cwd), sid)), launching_since=None)
                host.say_line(f"{n}: launching -> awake, pid {pid}")
            elif host.time.time() - (cur.get("launching_since") or 0) > host.LAUNCH_GRACE_MIN * 60:
                cur.update(state="asleep", pid=None, asleep_since=host.time.time(), slept_by="launch never came up",
                           launching_since=None)
                host.say_line(f"{n}: launching -> asleep (no session came up)")
