from pathlib import Path

from buildq.watchdog.constants import DEVLOP, TEAMS


def manifests(teams=None, devlop=None):
    """Every team's manifest, one per distinct file (production's teams/*.toml stems and every devlop/team-<x>
    folder): the first found of its placed copy team-<x>/team/manifest/<x>.toml, production's teams/<x>.toml, and its
    clone's first sorted team-<x>/design/*/teams/<x>.toml. Each row is that file's resolved path, listed once. A
    teams/ link whose target is some team's first found file (teams/jin-team.toml -> team-jin/team/manifest/jin.toml)
    adds no row of its own: the target's row, under its stem, stands for both. A link to any other file is a row of
    its own."""
    teams, devlop = Path(teams or TEAMS), Path(devlop or DEVLOP)
    names = {m.stem for m in teams.glob("*.toml")} | {f.name.removeprefix("team-") for f in devlop.glob("team-*")}
    found = []
    for name in sorted(names):
        folder = devlop / f"team-{name}"
        candidates = [folder / "team" / "manifest" / f"{name}.toml", teams / f"{name}.toml",
                      *sorted(folder.glob(f"design/*/teams/{name}.toml"))]
        first = next((m.resolve() for m in candidates if m.is_file()), None)
        if first and first not in found:
            found.append(first)
    return found
