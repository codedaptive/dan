import dan.landing.folders.sets as folders_sets
import dan.landing.publication.journal as publication_journal
from dan.landing.folders.named_live_records import named_live_records
from dan.landing.land_files import SETS_FILE
from dan.landing.publication.member_published import member_published
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def end_published_set(ports: LandingPorts, team: Team, zone: str) -> None:
    """Release other members' open requests, including held ones, once zone publishes all its named orders.
    Keep the set until every member publishes, then release all members' open requests and end the set.
    If a partner of a request to release has not joined, print it, release nothing and keep the set.
    A conflicting release prints a line and keeps that request's partners. Neither stops publication."""
    sets = read_record(ports.files, team.dir / SETS_FILE, {})
    for name, landing_set in sets.items():
        members = landing_set["members"]
        if zone not in folders_sets.member_zones(members):
            continue
        if publication_journal.set_published(ports, team, landing_set):
            folders_sets.end_set(ports, team, name, landing_set)
        elif member_published(ports, team, landing_set, zone):
            folders_sets.release_set_folders(
                ports, team, name, named_live_records(ports, team, [m for m in members if m["zone"] != zone])
            )
