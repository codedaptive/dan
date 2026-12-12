from pathlib import Path

from ..team.constants import TEAMS


def peers(team):
    """Each folder searched for other teams' manifests, in order (beside the sender's manifest, then TEAMS), with its
    manifests by name. A manifest that resolves to the sender's own is left out: teams/<team>.toml is often a symlink
    to it. A missing folder has none."""
    own = Path(team.manifest).resolve()
    for folder in (Path(team.manifest).parent, TEAMS):
        yield folder, [p for p in sorted(folder.glob("*.toml")) if p.resolve() != own]
