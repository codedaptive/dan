from pathlib import Path

from buildq.watchdog.constants import DEVLOP, TEAMS


def manifests(teams=None, devlop=None):
    """Every team's manifest, one per team (production's teams/*.toml stems and every devlop/team-<x> folder): the
    first found of its placed copy team-<x>/team/manifest/<x>.toml, production's teams/<x>.toml, and its clone's
    first sorted team-<x>/design/*/teams/<x>.toml."""
    teams, devlop = Path(teams or TEAMS), Path(devlop or DEVLOP)
    names = {m.stem for m in teams.glob("*.toml")} | {f.name.removeprefix("team-") for f in devlop.glob("team-*")}
    found = []
    for name in sorted(names):
        folder = devlop / f"team-{name}"
        candidates = [folder / "team" / "manifest" / f"{name}.toml", teams / f"{name}.toml",
                      *sorted(folder.glob(f"design/*/teams/{name}.toml"))]
        found += [m for m in candidates if m.is_file()][:1]
    return found
