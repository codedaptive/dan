# slow_previous: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def slow_previous(team, h):
    """(last survey's commit or None, its rows, the sites already reported, every site seen over the line) from
    <team>/land/slow-compile.json. The first format was a bare list of rows: its commit is the last validation that
    could have surveyed, and every site in it counts as reported and seen, so the first survey under the new rule names
    only what is new to the code."""
    p = team.dir / "slow-compile.json"
    data = json.loads(p.read_text()) if p.exists() else {}
    if isinstance(data, list):
        prev = next((row["commit"] for row in reversed(validation_rows(team))
                     if row.get("result") in ("pass", "fail") and row.get("commit") != h), None)
        sites = {slow_site(*r[:3]) for r in data}
        return prev, data, sites, set(sites)
    rows = data.get("rows", [])
    reported = {tuple(x) for x in data.get("reported", [])}
    seen = {tuple(x) for x in data.get("seen", [])} | {slow_site(*r[:3]) for r in rows} | reported
    return data.get("commit"), rows, reported, seen
