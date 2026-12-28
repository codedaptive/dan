from dan.landing.shared.order_records import order_records
from dan.ports.landing import LandingPorts


def held_requests(ports: LandingPorts, team) -> list[dict]:
    """Each open work order that is held, in work order order."""
    return sorted(({"wo": rec["wo"], "zone": rec["zone"], "held": rec["held"]}
                   for rec in order_records(ports, team) if rec.get("held")), key=lambda row: row["wo"])
