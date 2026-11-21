# landed_hashes: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def landed_hashes(team: Team) -> dict[str, str]:
    """Map every member of a landed set to its landing commit."""
    path = team.dir / "landed.log"
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []
    return {wo: row["hash"] for row in rows if row.get("hash") for wo in row["wos"]}
