# landings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def landings(team: Team) -> list[tuple[str, str, str | None]]:
    """Landed work orders in landing order: [(hash, wo, zone)]."""
    p = team.dir / "landed.log"
    rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()] if p.exists() else []
    return [(row["hash"], row["wos"][0], row.get("zone")) for row in rows if row.get("hash")]
