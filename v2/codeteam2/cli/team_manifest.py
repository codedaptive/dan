import tomllib
from pathlib import Path

from .peers import peers


def team_manifest(team, product: str) -> Path | None:
    """The manifest of another team that holds team `product` (any case), searched beside the sender's manifest, then
    in the checkout's teams/ folder: in each, `<product>.toml`, else the first manifest (by name) whose `product` key
    is it. The sender's own manifest is never returned. The path is as found, not resolved. None when neither folder
    names it."""
    prod = product.lower()
    for folder, manifests in peers(team):
        if folder / f"{prod}.toml" in manifests:
            return folder / f"{prod}.toml"
        found = next((p for p in manifests if _product(p) == prod), None)
        if found:
            return found
    return None


def _product(path):
    """The manifest's product key, lowercased; None for a manifest that cannot be read, decoded or parsed."""
    try:
        return str(tomllib.loads(path.read_text()).get("product", "")).lower()
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
