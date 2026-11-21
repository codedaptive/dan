"""team_manifests: the manifests the deck shows, by team name."""
from pathlib import Path

from ...team import CT_HOME


def team_manifests(teams_dir=None, *, home=None, devlop=None):
    """The manifests the deck shows, by team name. With teams_dir (a test's fixture), its *.toml only. Otherwise
    production's teams/*.toml, plus the manifest of each ~/devlop/team-<x> that keeps its own in its repo,
    design/*/teams/<x>.toml, and has none in teams/. That is restart-loops.py's rule. codeteam-jj's manifest lives
    in its own clone, and the deck did not show it (Bob, 2026-11-12, D380)."""
    if teams_dir is not None:
        return sorted(Path(teams_dir).glob("*.toml"))
    found = {p.stem: p for p in sorted(Path(home or CT_HOME).joinpath("teams").glob("*.toml"))}
    for folder in sorted(Path(devlop or Path.home() / "devlop").glob("team-*")):
        name = folder.name.removeprefix("team-")
        if name not in found:
            own = sorted(folder.glob(f"design/*/teams/{name}.toml"))
            if own:
                found[name] = own[0]
    return [found[name] for name in sorted(found)]
