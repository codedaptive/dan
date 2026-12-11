# queue_rows: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def queue_rows(team, queued: dict) -> list[tuple[str, dict]]:
    """The queue's lines in take order (D575: land-next's entries, then priority, then queue order), each with what its
    entry waits for (entry_waits): (line ending `waits: <state>`, the waits dict). queued maps entry path to entry."""
    priorities = queue_priorities(team, queued)
    running = running_batch_wos(str(team.manifest))
    rows, ready = [], 0
    for p, e in sorted(queued.items(), key=lambda item: priorities[item[0]]):
        waits = entry_waits(team, e, running, ready)
        ready += not e.get("hold") and e.get("review") == "land"
        rows.append((f"{p.stem}  prio {'next' if priorities[p] < 0 else priorities[p]}  "
                     f"{'HELD ' if e.get('hold') else ''}{e['queued']}  {'  '.join(e['wos'])}  waits: {waits['text']}",
                     waits))
    return rows
