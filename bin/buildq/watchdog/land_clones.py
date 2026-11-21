import os
from pathlib import Path


def land_clones(cfg, root):
    """{"itest": path, "validate": path}: the landing tool's long-lived clones of a team with [land]. Stage 5 rechecks
    in land/itest. Stage 6 has a clone here unless it validates on another machine ([land.alphallm], or a
    [land.validate] that is not local), as codeteam-land's validation tier says."""
    land = cfg.get("land")
    if not isinstance(land, dict):
        return {}
    clones = {"itest": root / "land" / "itest"}
    tier = land.get("alphallm") or land.get("validate") or {}
    if not tier:
        clones["validate"] = root / "land" / "validate"
    elif tier.get("local") and tier.get("path"):
        clones["validate"] = Path(os.path.expanduser(tier["path"]))
    return clones
