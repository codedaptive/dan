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
        # Each in its own try, so one failing stops neither the others nor the landings (D497); git's die() exits.
        for name, step in (("clean_idle", clean_idle), ("finish_ended_folders", finish_ended_folders),
                           ("remove_finished_v54_trees", remove_finished_v54_trees),
                           ("sweep_cache_shells", sweep_cache_shells)):
            try:
                step(team)
            except (Exception, SystemExit) as ex:
                print(f"{name}: {type(ex).__name__}: {ex}", file=sys.stderr, flush=True)
    return last_house, last_clean
