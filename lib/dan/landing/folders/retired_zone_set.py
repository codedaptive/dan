import dan.landing.landing.integration as landing_integration
import dan.landing.publication.followups as publication_followups
from dan.landing.folders.retired_sets import retired_sets
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def retired_zone_set(ports: LandingPorts, team: LandingTeam, zone: str) -> dict | None:
    named = None
    for record in retired_sets(ports, team):
        members = record["members"]
        requests = {member["wo"] for member in members if member["zone"] == zone}
        if not requests:
            continue
        if named is None:
            commit = landing_integration.zone_squash_commit(ports, team, zone)
            named = None if commit is None else publication_followups.squash_wos(ports, team.repo, commit)
            if not named:
                return None
        if not requests.isdisjoint(named):
            return {**record, "partners": [m["zone"] for m in members if m["zone"] != zone]}
    return None
