# drive_buildq_restart: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def drive_buildq_restart(team: Team) -> None:
    if not own_checkout(team):
        return
    try:
        buildq_restart_step(team)
    except Exception as ex:
        print(f"buildq_restart_step: {type(ex).__name__}: {ex}", file=sys.stderr, flush=True)
