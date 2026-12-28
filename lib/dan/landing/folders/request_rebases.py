from dan.landing.shared.order_records import order_records
from dan.ports.landing import LandingPorts


def request_rebases(ports: LandingPorts, team) -> list[dict]:
    """Each open work order's rebase count, in record filename order."""
    return [{"wo": rec["wo"], "zone": rec["zone"],
             "rebases": rec["rebases"] if type(rec.get("rebases")) is int else 0}
            for rec in order_records(ports, team)]
