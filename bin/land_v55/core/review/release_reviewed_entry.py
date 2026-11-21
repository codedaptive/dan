# release_reviewed_entry: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def release_reviewed_entry(team: Team, wo: str) -> None:
    p = entry_path(team, wo)
    if p is None:
        return
    entry = json.loads(p.read_text())
    records = review_records(team)
    if all(records.get(member, {}).get("state") == "land" for member in entry["wos"]):
        entry["review"] = "land"
        p.write_text(json.dumps(entry, indent=1) + "\n")
