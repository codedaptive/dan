# cmd_queue: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_queue(team, a):
    """List the queue in the order queue-run takes it (D575): land-next's entries, then priority, then queue order."""
    prune_queue(team)
    queued = {p: json.loads(p.read_text()) for p in entries(team)}
    if not queued:
        print("queue empty")
    priorities = queue_priorities(team, queued)
    for p, e in sorted(queued.items(), key=lambda item: priorities[item[0]]):
        prio = "next" if priorities[p] < 0 else priorities[p]
        print(f"{p.stem}  prio {prio}  {'HELD ' if e.get('hold') else ''}{e['queued']}  {'  '.join(e['wos'])}")
