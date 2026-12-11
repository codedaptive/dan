from .team_manifest import team_manifest


def other_team(team, name, kind):
    """The manifest of another team when a message names it: `Orc-<Product>` or `<Product>-Orc` (any kind), or
    `codeteam` with a REQUEST from a product team (process requests go to team codeteam). None for the sender's own
    product or a product no manifest beside the sender's or in the checkout's teams/ folder names."""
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
    return team_manifest(team, prod)
