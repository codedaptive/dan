# cmd_queue: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_queue(team, a):
    """List the queue in the order queue-run takes it (queue_rows), then the held v5.5 squashes (held_squash_rows).
    Each line ends with `waits: <state>` (entry_waits). --waiting-on NAME keeps the entries waiting on NAME's review,
    oldest request first (waiting_rows), and lists no held squash. The fields before `waits:` keep their form:
    sessions and tools read these lines, so the form is kept stable."""
    prune_queue(team)
    queued = {p: json.loads(p.read_text()) for p in entries(team)}
    rows = queue_rows(team, queued)
    if a.waiting_on:
        rows = waiting_rows(rows, a.waiting_on)
        if not rows:
            print(f"nothing waits on {a.waiting_on}")
        for line, _ in rows:
            print(line)
        return
    held = held_squash_rows(team)
    if not rows and not held:
        print("queue empty")
    for line, _ in rows:
        print(line)
    for line in held:
        print(line)
