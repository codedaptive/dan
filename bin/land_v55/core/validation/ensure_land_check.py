# ensure_land_check: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def ensure_land_check(team: Team, a: dict) -> str | None:
    try:
        if installed_land_check_digest(a) == land_check_digest():
            return None
    except (Exception, SystemExit):
        pass                                        # an unreadable installed copy also needs reinstalling
    error = install_land_check(team, a)
    if error is None:
        return None
    return (f"Installed land-check is stale (differs from this codeteam-land's) and could not be reinstalled: "
            f"{error!r}. Manual fix: codeteam-land {team.manifest} alpha-install")
