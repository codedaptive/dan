from dan.landing.land_files import LANDING_FILE
from dan.landing.landing.membership import landing_members
from dan.landing.landing.restore_dropped_sets import restore_dropped_sets
from dan.landing.landing.still_landed import still_landed
from dan.landing.shared.commands import die
from dan.landing.shared.records import save_record
from dan.landing.shared.without_dead_g7 import without_dead_g7
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def require_intact(ports: LandingPorts, team: LandingTeam, what: str, rec: dict) -> None:
    trimmed = still_landed(ports, team, rec)
    if trimmed is rec:
        return
    kept = set() if trimmed is None else {m["change_id"] for m in landing_members(trimmed)}
    dropped = [m["change_id"] for m in landing_members(rec) if m["change_id"] not in kept]
    if "g7_started" in without_dead_g7(ports, rec):
        die(ports, f"{what}: {' '.join(dropped)} are no longer on {team.integration}; "
            f"G7 started at {rec['g7_started']} (g7-run pid {rec['g7_pid']})")
    trimmed = restore_dropped_sets(ports, team, rec, trimmed)
    if trimmed is None:
        ports.files.remove(team.dir / LANDING_FILE, missing_ok=True)
    else:
        save_record(ports, team.dir / LANDING_FILE, trimmed)
    die(ports, f"{what}: {' '.join(dropped)} left the waiting record: no longer on {team.integration}; "
        "land-change --all stages them again")
