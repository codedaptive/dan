# runner_unmoved: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def runner_unmoved(team: Team, command: str) -> bool:
    # A [land] v55 team has no landing branch, so the v5.4 move check does not apply to its runners.
    if team.v55 or not v54_unmoved(team):
        return False
    path = team.dir / f"{command}-not-moved.json"
    printed = json.loads(path.read_text()) if path.exists() else None
    stamp = time.time()
    # Persist per runner so a process restart does not repeat the hourly log line.
    if printed is None or stamp - printed["time"] >= 3600:
        print(NOT_MOVED, file=sys.stderr, flush=True)
        save_record(path, {"time": stamp})
    return True
