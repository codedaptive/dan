import time


def cmd_tail(team, rt, a):
    """Follow the team's messages as they come (Ctrl-C to stop)."""
    seen = 0
    for m in rt.store.recent(limit=a.lines):
        print(f"{m['ts'][11:16]} #{m['id']} {m['sender']} -> {m['recipient']} {m['kind']}: {' '.join(m['body'].split())[:220]}", flush=True)
        seen = m["id"]
    while True:
        time.sleep(2)
        for m in rt.store.after(seen):
            print(f"{m['ts'][11:16]} #{m['id']} {m['sender']} -> {m['recipient']} {m['kind']}: "
                  f"{' '.join(m['body'].split())[:220]}", flush=True)
            seen = m["id"]
