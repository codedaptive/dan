from pathlib import Path

from dan.manifest import reader
from dan.model.team import Team

from dan.team.constants import TEAMS


def peers(team):
    """Each folder searched for other teams' manifests, in order (beside the sender's manifest, then TEAMS), with its
    manifests by name. A manifest that resolves to the sender's own is left out: teams/<team>.toml is often a symlink
    to it. A missing folder has none."""
    own = Path(team.manifest).resolve()
    for folder in (Path(team.manifest).parent, TEAMS):
        yield folder, [p for p in sorted(folder.glob("*.toml")) if p.resolve() != own]


def peer_manifest(team, product: str) -> Path | None:
    """The manifest of another team that holds team `product` (any case), searched beside the sender's manifest, then
    in the checkout's teams/ folder: in each, `<product>.toml`, else the first manifest (by name) whose `product` key
    is it. The sender's own manifest is never returned. The path is as found, not resolved. None when neither folder
    names it."""
    prod = product.lower()
    for folder, manifests in peers(team):
        if folder / f"{prod}.toml" in manifests:
            return folder / f"{prod}.toml"
        for path in manifests:
            data = peer_data(path)
            if data is not None and str(data.get("product", "")).lower() == prod:
                return path
    return None


def peer_data(path: Path) -> Team | None:
    """A peer that cannot be read or decoded is skipped, even when looking up an assistant."""
    try:
        return reader.loads(path.read_text())
    except (OSError, UnicodeDecodeError, reader.TOMLDecodeError):
        return None
