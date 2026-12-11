from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def last_activity(t, n, e):
    times = [e.get("launched_at", 0), e.get("activity_floor", 0)]
    read = t.inbox(n) / "read"
    for f in read.glob("*.json") if read.exists() else []:
        try:
            if host.json.loads(f.read_text()).get("from") != host.IDLE_SENDER:
                times.append(f.stat().st_mtime)
        except (OSError, ValueError):
            continue
    return max(times)
