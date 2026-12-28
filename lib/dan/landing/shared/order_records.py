from dan.landing.shared.records import open_records
from dan.ports.landing import LandingPorts


def order_records(ports: LandingPorts, team) -> list[dict]:
    """The open records that name a work order and its zone, in record filename order."""
    return [rec for _, rec in open_records(ports, team)
            if isinstance(rec, dict) and isinstance(rec.get("wo"), str) and isinstance(rec.get("zone"), str)]
