host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def last_activity(entry):
    _, _, done = host.mail_dirs(entry["mail"])
    times = [entry.get("launched_at", 0), entry.get("activity_floor", 0)]
    if done.is_dir():
        times += [f.stat().st_mtime for f in done.glob("*.md") if not f.name.startswith(host.IDLE_CHECK)]
    return max(times)
