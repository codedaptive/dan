# union_family: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def union_family(pattern: str) -> str:
    """The union log family a path pattern names, by its last component: CHANGELOG, or ""."""
    return "CHANGELOG" if "CHANGELOG" in pattern.rstrip("/").rsplit("/", 1)[-1].upper() else ""
