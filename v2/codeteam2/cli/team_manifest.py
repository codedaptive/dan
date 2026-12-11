import tomllib
from pathlib import Path

from ..team.constants import CT_HOME

# The codeteam checkout's teams/ folder; read at call time so tests patch it.
TEAMS = CT_HOME / "teams"


def team_manifest(team, product: str) -> Path | None:
    """The manifest of another team that holds team `product` (any case), searched beside the sender's manifest, then
    in the checkout's teams/ folder: in each, `<product>.toml`, else the first manifest (by name) whose `product` key
    is it. The sender's own manifest is never returned. The path is as found, not resolved. None when neither folder
    names it."""
    prod = product.lower()
    for folder, manifests in peers(team):
        if folder / f"{prod}.toml" in manifests:
            return folder / f"{prod}.toml"
        # A team's manifest is not always named after its product (jin-team.toml holds product "jin").
        found = next((p for p in manifests if _product(p) == prod), None)
        if found:
            return found
    return None


def peers(team):
    """Each folder searched for other teams' manifests, in order (beside the sender's manifest, then TEAMS), with its
    manifests by name. A manifest that resolves to the sender's own is left out: teams/<team>.toml is often a symlink
    to it. A missing folder has none."""
    own = Path(team.manifest).resolve()
    for folder in (Path(team.manifest).parent, TEAMS):
        yield folder, [p for p in sorted(folder.glob("*.toml")) if p.resolve() != own]


def _product(path):
    """The manifest's product key, lowercased; None for a manifest that cannot be read, decoded or parsed."""
    try:
        return str(tomllib.loads(path.read_text()).get("product", "")).lower()
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
