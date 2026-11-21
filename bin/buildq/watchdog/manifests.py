from pathlib import Path

from buildq.watchdog.constants import DEVLOP, TEAMS


def manifests(teams=None, devlop=None):
    """Every team's manifest: production's teams/*.toml, then, for a team marked up (team-<x>/team/v2/up) with none
    there, the one in its own clone (team-<x>/design/*/teams/<x>.toml). codeteam-jj's is there: its loop died when the
    disk filled at 09:15 on 11-13 and stayed down until 12:47, because only teams/*.toml were checked (D380, D409)."""
    found = sorted(Path(teams or TEAMS).glob("*.toml"))
    named = {m.stem for m in found}
    for up in sorted(Path(devlop or DEVLOP).glob("team-*/team/v2/up")):
        folder = up.parents[2]
        name = folder.name.removeprefix("team-")
        if name not in named:
            found += sorted(folder.glob(f"design/*/teams/{name}.toml"))[:1]
    return found
