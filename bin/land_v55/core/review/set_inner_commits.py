# set_inner_commits: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def set_inner_commits(team: Team) -> set[str]:
    """The landing commits of a --with set's members before its last. Stage 4 merges a set member by member and moves
    landing once, to the last, so only that commit holds the whole set; Stages 6 and 7 never stop at the others
    (Orc-Moot #4017, D368: Stage 7 promoted GeniusLocusKit's changed API without mootx01's caller change). A row
    names its set since D368; an older one is read from its work order's landed record."""
    groups: dict[tuple[str, ...], list[str]] = {}
    for row in read_landing_rows(team):
        if not row.get("hash") or not row.get("wos"):
            continue
        members = row.get("set")
        if not members:
            try:
                members = (landed_rec(team, row["wos"][0]) or {}).get("set")
            except (OSError, ValueError):
                members = None
        if members and len(members) > 1:
            groups.setdefault(tuple(sorted(members)), []).append(row["hash"])
    return {commit for commits in groups.values() for commit in commits[:-1]}
