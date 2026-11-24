# cmd_queue: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_queue(team, a):
    """List the queue in the order queue-run takes it (D575): land-next's entries, then priority, then queue order.
    Each line ends with `waits: <state>` (entry_waits). --waiting-on NAME keeps the entries waiting on NAME's review,
    oldest request first; sessions and tools read these lines, so their form stays as it is."""
    prune_queue(team)
    queued = {p: json.loads(p.read_text()) for p in entries(team)}
    if not queued and not a.waiting_on:
        print("queue empty")
    priorities = queue_priorities(team, queued)
    running = running_batch_wos()
    rows, ready = [], 0
    for p, e in sorted(queued.items(), key=lambda item: priorities[item[0]]):
        waits = entry_waits(team, e, running, ready)
        ready += not e.get("hold") and e.get("review") == "land"
        prio = "next" if priorities[p] < 0 else priorities[p]
        line = f"{p.stem}  prio {prio}  {'HELD ' if e.get('hold') else ''}{e['queued']}  {'  '.join(e['wos'])}"
        rows.append((f"{line}  waits: {waits['text']}", waits))
    if a.waiting_on:
        name = a.waiting_on.casefold()
        # sorted is stable, so entries asked at the same time keep their take order.
        rows = sorted(((line, w) for line, w in rows if name in (n.casefold() for n in w["names"])),
                      key=lambda row: dt.datetime.fromisoformat(row[1]["asked"]))
        if not rows:
            print(f"nothing waits on {a.waiting_on}")
    for line, _ in rows:
        print(line)
