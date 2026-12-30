from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def feature_parents(ports: LandingPorts, team: LandingTeam) -> dict[str, str]:
    """{work order: parent} for every request record that names a feature parent; a live record wins."""
    parents: dict[str, str] = {}
    for record in ports.open_orders.records_live_first(team):
        if record.get("parent"):
            parents.setdefault(record["wo"], record["parent"])
    return parents
