"""team_manifests: the manifests the deck shows, by team name."""
from pathlib import Path

from dan.team.constants import CT_HOME
from dan.team.entries import regular


def team_manifests(ports, teams_dir=None, *, home=None, devlop=None):
    """The manifests the deck shows, by team name. With teams_dir (a test's fixture), its *.toml only. Otherwise,
    for each team x, the first found of <devlop or ~/devlop>/team-x/team/manifest/x.toml, then
    <home or CT_HOME>/teams/x.toml, then team-x/design/*/teams/x.toml (first in sorted order). The team's own
    placed copy wins because CT_HOME's teams/ can hold lagging copies of other teams' manifests.
    Teams that keep their manifest in their own repo are shown too (Bob, 2026-11-12). A leading ~ in
    teams_dir, home or devlop is the user's home."""
    if teams_dir is not None:
        return sorted(ports.files.glob(ports.expand(Path(teams_dir)), '*.toml'))
    root = ports.expand(Path(devlop or ports.home / "devlop"))
    teams = ports.expand(Path(home or CT_HOME)) / "teams"
    names = {p.stem for p in ports.files.glob(teams, '*.toml')} | {f.name.removeprefix("team-") for f in ports.files.glob(root, 'team-*')}
    found = []
    for name in sorted(names):
        own = root / f"team-{name}"
        places = [own / "team" / "manifest" / f"{name}.toml", teams / f"{name}.toml",
                  *sorted(ports.files.glob(own, f'design/*/teams/{name}.toml'))]
        found += [p for p in places if regular(ports.files, p)][:1]
    # One row per manifest file: a renamed team keeps a compatibility link (teams/dan.toml -> codeteam-jj.toml,
    # team-tessera -> team-ting, teams/jin-team.toml -> team-jin's), which named it twice (creator 12-11).
    seen, out = set(), []
    for p in found:
        key = ports.files.resolve(p)
        if key not in seen:
            seen.add(key); out.append(p)
    return out
