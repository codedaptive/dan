from dan.team.tool_senders import TOOL_SENDERS


def cmd_tail(ports, team, rt, a):
    seen = 0
    for m in rt.store.recent(limit=a.lines):
        ports.out(_line(m), flush=True)
        seen = m["id"]
    while True:
        ports.clock.sleep(2)
        for m in rt.store.after(seen):
            ports.out(_line(m), flush=True)
            seen = m["id"]


def _line(m):
    note = f" ({m['note']})" if m["target"] in TOOL_SENDERS and m["note"] else ""
    return (f"{m['ts'][11:16]} #{m['id']} {m['sender']} -> {m['recipient']} {m['kind']}: "
            f"{' '.join(m['body'].split())[:220]}{note}")
