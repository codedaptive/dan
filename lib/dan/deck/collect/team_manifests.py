"""team_manifests: the manifests the deck shows, by team name."""
from dan.team.constants import CT_HOME
from dan.ports.files import is_file

from ..expand_user import expand_user


def team_manifests(ports, teams_dir=None, *, home=None, devlop=None):
    if teams_dir is not None:
        return sorted(ports.files.glob(expand_user(ports.files, teams_dir), '*.toml'))
    root = expand_user(ports.files, devlop or ports.home / "devlop")
    teams = expand_user(ports.files, home or CT_HOME) / "teams"
    names = {p.stem for p in ports.files.glob(teams, '*.toml')} | {f.name.removeprefix("team-") for f in ports.files.glob(root, 'team-*')}
    found = []
    for name in sorted(names):
        own = root / f"team-{name}"
        places = [own / "team" / "manifest" / f"{name}.toml", teams / f"{name}.toml",
                  *sorted(ports.files.glob(own, f'design/*/teams/{name}.toml'))]
        found += [p for p in places if is_file(ports.files, p)][:1]
    # One row per manifest file: a renamed team keeps a compatibility link (teams/dan.toml -> codeteam-jj.toml,
    # team-tessera -> team-ting, teams/jin-team.toml -> team-jin's), which named it twice (creator 12-11).
    seen, out = set(), []
    for p in found:
        key = ports.files.resolve(p)
        if key not in seen:
            seen.add(key); out.append(p)
    return out
