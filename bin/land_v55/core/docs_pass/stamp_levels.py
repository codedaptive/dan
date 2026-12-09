# stamp_levels: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stamp_levels(take: list[dict]) -> tuple[dict, set[tuple]]:
    levels, groups = {}, set()
    for row in take:
        for file, level in row["docs"].items():
            if level != "hand":
                levels[file] = max(levels.get(file) or level, level, key=LEVELS.index)
            # None means hand: only hand rows touched the file; any level row replaces it.
            levels.setdefault(file, None)
        if len(row.get("together") or []) > 1:
            groups.add(tuple(sorted(row["together"])))
    return levels, groups
