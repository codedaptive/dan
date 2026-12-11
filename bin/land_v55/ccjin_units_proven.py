from __future__ import annotations

host: object


def ccjin_units_proven(team: Team, tree: Path, zone: str) -> bool:
    """Whether ccjin's verdict stands proven for every one of the zone's unit check ids (zone_check_ids; SPEC v5.5 §1
    principle 8): `ccjin status <ids> --json` run in tree with the team's unit env lists each id with verdict
    "proven". True when the zone has no unit id. False when a check file cannot be read, ccjin is not found, its
    answer cannot be read, or an id is missing or not proven. No commit is read."""
    try:
        ids = host.zone_check_ids(team, tree, zone, "unit")
    except ValueError:
        return False
    if not ids:
        return True
    ccjin = host.find_tool("ccjin")[0]
    if ccjin is None:
        return False
    checks = host.ccjin_answer(ccjin, ["status", *ids, "--json"], tree, host.team_env(team, "unit"))
    if checks is None:
        return False
    verdicts = {check.get("id"): check.get("verdict") for check in checks}
    return all(verdicts.get(check) == "proven" for check in ids)
