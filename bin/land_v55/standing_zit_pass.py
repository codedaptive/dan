from __future__ import annotations

host: object


def standing_zit_pass(team: Team, zone: str, tip: str) -> str | None:
    """The commit P of landed.log's last G4 row for zone/<zone> (a row with "passed") when that row passed and the
    files changed from P to tip touch nothing G4 ran on, the zone folder's paths (zone_folder_paths: the whole tree
    for orc) (SPEC v5.5 §1 principle 7, §6 step 5); else None, also when git cannot say what changed."""
    key = f"zone/{zone}"
    row = next((row for row in reversed(host.read_landing_rows(team))
                if row.get("zit") == key and "passed" in row), None)
    if not row or row["passed"] is not True:
        return None
    changed = host.changed_since(team, row["commit"], tip)
    if changed is None or host.touches_zone({zone: host.zone_folder_paths(team, zone)}, changed, zone):
        return None
    return row["commit"]
