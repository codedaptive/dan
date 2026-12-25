from dan.zone._zone_dir import _zone_dir


def proof_zone(*, ports) -> str | None:
    zone = _zone_dir(ports=ports)
    return None if zone == "." else zone
