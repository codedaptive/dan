# cmd_host_release: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def cmd_host_release(team: Team, a) -> None:
    try:
        released = HostReservation(HERE.parent / "run").release(a.host, team.manifest.stem, time.time())
    except ValueError as ex:
        die(f"host-release: {ex}")
    if not released:
        die(f"host-release: {a.host} is reserved by another team, not {team.manifest.stem}")
    print(f"{a.host} released")
