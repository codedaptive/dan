from pathlib import Path

from dan.model.team import Team
from dan.team.constants import TEAMS
from dan.team.mail_route import MailRoute


def peers(ports, team):
    """Each folder searched for other teams' manifests, in order (beside the sender's manifest, then TEAMS), with its
    manifests by name. A manifest that resolves to the sender's own is left out: teams/<team>.toml is often a symlink
    to it. A missing folder has none."""
    own = ports.files.resolve(team.manifest)
    for folder in (Path(team.manifest).parent, TEAMS):
        yield folder, [p for p in sorted(ports.files.glob(folder, "*.toml")) if ports.files.resolve(p) != own]


def peer_manifest(ports, team, product: str) -> Path | None:
    """The manifest of another team that holds team `product` (any case), searched beside the sender's manifest, then
    in the checkout's teams/ folder: in each, `<product>.toml`, else the first manifest (by name) whose `product` key
    is it, else a link whose target is not on this machine (another machine's team) and whose resolved stem is it. The
    sender's own manifest is never returned. The path is as found, not resolved. None when neither folder names it."""
    prod = product.lower()
    for folder, manifests in peers(ports, team):
        if folder / f"{prod}.toml" in manifests:
            return folder / f"{prod}.toml"
        for path in manifests:
            data = peer_data(ports, path)
            if data is not None and str(data.get("product", "")).lower() == prod:
                return path
            if data is None and not ports.files.exists(path):
                where = ports.files.resolve(path)
                if ports.destination(str(where)) is not None and MailRoute.team_of(where).lower() == prod:
                    return path
    return None


def peer_data(ports, path: Path) -> Team | None:
    """A peer that cannot be read or decoded is skipped, even when looking up an assistant."""
    try:
        return ports.files.read_manifest(path)
    except (OSError, ValueError):
        return None
