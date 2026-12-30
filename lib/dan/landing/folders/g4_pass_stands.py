from dan.landing.folders.feature_results_stand import feature_results_stand
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.reach.paths import touches_zone
from dan.landing.review.records import read_landing_rows
from dan.landing.validation.changes import changed_since
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def g4_pass_stands(ports: LandingPorts, team: LandingTeam, zone: str, tip: str) -> dict | None:
    """Return the zone's last G4 row if its pass still covers tip and the zone's feature children."""
    key = f"zone/{zone}"
    row = next((row for row in reversed(read_landing_rows(team, ports=ports))
                if row.get("zit") == key and ("passed" in row or "result_ids" in row)), None)
    if row is None or row.get("passed") is not True:
        return None
    tested = row.get("tip", row["commit"])
    if tested != tip:
        changed = changed_since(ports, team, tested, tip)
        if changed is None or touches_zone({zone: zone_folder_paths(ports, team, zone)}, changed, zone):
            return None
    return row if feature_results_stand(ports, team, zone) else None
