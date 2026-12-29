import dan.landing.publication.followups as publication_followups
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def carried_children(
    ports: LandingPorts, team: LandingTeam, commits: dict[str, str | None], parents: dict[str, str]
) -> dict[str, dict[str, str]]:
    """{key: {work order: parent}} for the feature children that each key's squash commit carries."""
    carried = {}
    for key, commit in commits.items():
        names = publication_followups.squash_wos(ports, team.repo, commit) if parents and commit else None
        carried[key] = {wo: parents[wo] for wo in names or () if wo in parents}
    return carried
