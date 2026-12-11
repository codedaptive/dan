# check_combined_members: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def check_combined_members(team: Team, members: list[tuple[dict, str | None]], base: str) -> tuple[list[str], list[str]]:
    first = members[0][0]
    tree = first["tree"]
    is_set = len(members) > 1
    try:
        if is_set:
            merge_set_tips(tree, members)
        own = own_base(team, tree)
        files = changed_files(tree, own)
        if is_set:
            prove_set_units(team, members, files)
        zones = check_integration(team, first, all(docs for _, docs in members), files=files, base=own)
        return zones, reach(team, tree, files, base=own)
    finally:
        if is_set:
            git(tree, "checkout", "-q", first["branch"])
