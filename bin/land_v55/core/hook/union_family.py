# union_family: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def union_family(pattern: str) -> str:
    """The append-only log family a path pattern names, by its last component: CHANGELOG, DECISIONS, or ""."""
    name = pattern.rstrip("/").rsplit("/", 1)[-1].upper()
    return next((fam for fam in ("CHANGELOG", "DECISIONS") if fam in name), "")
