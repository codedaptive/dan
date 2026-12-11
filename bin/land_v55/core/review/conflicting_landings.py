# conflicting_landings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def conflicting_landings(team: Team, base: str, old: str, files: list[str],
                         tips: Iterable[str] = ()) -> list[str]:
    return [wo for wo, changed in intervening_landings(team, base, old, tips=tips)
            if set(changed).intersection(files)]
