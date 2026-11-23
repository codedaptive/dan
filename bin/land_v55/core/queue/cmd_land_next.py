# cmd_land_next: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_land_next(team, a):
    if not team.wo_file(a.wo).exists():
        die(f"{a.wo} has landed or has no record: nothing to move")
    p = entry_path(team, a.wo) or die(f"{a.wo} is not queued")
    e = json.loads(p.read_text())
    if e.get("hold"):
        # A hold set because members' branches moved is re-set by the next pass: its way out is cancel and land again.
        die(_moved_line(team, a.wo, e, SimpleNamespace(**globals()), "is held")
            or f"{a.wo} is held: release it with wo-hold {a.wo} --release first")
    # Queue order is filename order and stamps start with the year; "0-<decreasing>" sorts first, latest first.
    # queue-run's priority order (queue_priorities, D575) gives a "0-" entry -1, so it stays ahead of every class.
    p.rename(p.with_name(f"0-{10**13 - int(time.time() * 1000):013d}-{a.wo}.json"))
    print(f"{a.wo}: moved to the front")
