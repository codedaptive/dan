import tomllib
from pathlib import Path


def other_team(team, name, kind):
    """The manifest of another team when a message names it: `Orc-<Product>` or `<Product>-Orc` (any kind), or
    `codeteam` with a REQUEST from a product team (process requests go to team codeteam). None for the sender's own
    product or a product no manifest beside the sender's names."""
    low = name.strip().lower()
    if low == "codeteam":
        prod = "codeteam" if kind == "REQUEST" else None
    elif low.startswith("orc-"):
        prod = low[4:]
    elif low.endswith("-orc"):
        prod = low[:-4]
    else:
        prod = None
    if not prod or prod == str(team.product).lower():
        return None
    here = Path(team.manifest).parent
    m = here / f"{prod}.toml"
    if m.exists():
        return m
    # A team's manifest is not always named after its product (ccjin.toml holds product "jin").
    return next((p for p in sorted(here.glob("*.toml")) if _product(p) == prod), None)


def _product(path):
    """The manifest's product key, lowercased; None for a manifest that cannot be read, decoded or parsed."""
    try:
        return str(tomllib.loads(path.read_text()).get("product", "")).lower()
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
