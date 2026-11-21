# stamp_owed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stamp_owed(row: dict, seen: set[str], base: str, h: str, is_ancestor: Callable[[str, str], bool]) -> bool:
    return bool(row.get("hash") and row.get("wos") and row["wos"][0] not in seen
                and not is_ancestor(row["hash"], base) and is_ancestor(row["hash"], h))
