# queue_maintenance: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def queue_maintenance(team: Team, once: bool, last_house: float, last_clean: float) -> tuple[float, float]:
    if once or time.time() - last_house > 60:
        last_house = time.time()
        prune_queue(team)
        try:
            features_due_locked(team)
        except Exception as ex:
            print(f"features_due: {type(ex).__name__}: {ex}", file=sys.stderr, flush=True)
    if not once and time.time() - last_clean > 3600:
        last_clean = time.time()
        try:
            clean_idle(team)
        except (Exception, SystemExit) as ex:      # housekeeping never stops landings (D497); git's die() exits
            print(f"clean_idle: {type(ex).__name__}: {ex}", file=sys.stderr, flush=True)
    return last_house, last_clean
