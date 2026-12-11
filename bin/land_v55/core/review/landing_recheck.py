# landing_recheck: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def landing_recheck(team: Team, entry: dict, old: str, tip: str) -> bool:
    landings = intervening_landings(team, entry["base"], old, builds=True, tips=[t for _, t in entry_members(entry)])
    overlaps = overlapping(team.zones, landings, entry["zones"], team.c("docs_only_suffixes", [".md"]))
    if not overlaps:
        return False
    row = recheck_row(tip, entry["wo"], overlaps, entry["zones"], now())
    row["files"] = out(team.repo, "diff", "--name-only", old, tip).splitlines()    # the test roots it changed
    if len(entry_members(entry)) > 1:
        row["set"] = [wo for wo, _ in entry_members(entry)]
    with open(team.dir / "recheck.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")
    return True
