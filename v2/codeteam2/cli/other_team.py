from pathlib import Path


def other_team(team, name, kind):
    """The manifest of another team when a message names it: `Orc-<Product>` (any kind), or `codeteam` / `Orc-Codeteam`
    with a REQUEST from a product team (process requests go to team codeteam, Bob's 11-07 rule). None otherwise.
    Problem 11 (2026-11-08): such mail stayed in the sender's own store, where nobody read it."""
    low = name.strip().lower()
    if low == "codeteam":
        prod = "codeteam" if kind == "REQUEST" else None
    elif low.startswith("orc-"):
        prod = low[4:]
    else:
        prod = None
    if not prod or prod == str(team.product).lower():
        return None
    m = Path(team.manifest).parent / f"{prod}.toml"
    return m if m.exists() else None
